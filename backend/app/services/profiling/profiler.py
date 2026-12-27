"""Deterministic dataset profiling engine."""

from __future__ import annotations

import warnings
from typing import Any

import numpy as np
import pandas as pd

from app.services.analytics.engine import DATE_DTYPES, NUMERIC_DTYPES
from app.services.ingestion.parser import infer_schema, to_json_value


def _profile_numeric(series: pd.Series) -> dict[str, Any]:
    nums = pd.to_numeric(series, errors="coerce").dropna()
    if len(nums) == 0:
        return {}
    q1 = float(nums.quantile(0.25))
    q3 = float(nums.quantile(0.75))
    iqr = q3 - q1
    lower_bound = q1 - 1.5 * iqr
    upper_bound = q3 + 1.5 * iqr
    outlier_count = int(((nums < lower_bound) | (nums > upper_bound)).sum()) if iqr > 0 else 0

    counts, edges = np.histogram(nums.to_numpy(dtype=float), bins=min(14, max(5, nums.nunique())))
    histogram = [
        {
            "bin": f"{edges[i]:.1f}–{edges[i + 1]:.1f}",
            "start": to_json_value(round(float(edges[i]), 4)),
            "end": to_json_value(round(float(edges[i + 1]), 4)),
            "count": int(counts[i]),
        }
        for i in range(len(counts))
    ]
    return {
        "min": to_json_value(round(float(nums.min()), 4)),
        "max": to_json_value(round(float(nums.max()), 4)),
        "mean": to_json_value(round(float(nums.mean()), 4)),
        "median": to_json_value(round(float(nums.median()), 4)),
        "std": to_json_value(round(float(nums.std(ddof=1)), 4)) if len(nums) > 1 else 0.0,
        "q1": to_json_value(round(q1, 4)),
        "q3": to_json_value(round(q3, 4)),
        "iqr": to_json_value(round(iqr, 4)),
        "zero_count": int((nums == 0).sum()),
        "negative_count": int((nums < 0).sum()),
        "outlier_count": outlier_count,
        "outlier_lower_bound": to_json_value(round(lower_bound, 4)),
        "outlier_upper_bound": to_json_value(round(upper_bound, 4)),
        "outlier_method": "IQR (1.5 × IQR)",
        "histogram": histogram,
    }


def _profile_categorical(series: pd.Series) -> dict[str, Any]:
    clean = series.dropna().astype(str).str.strip()
    clean = clean[clean != ""]
    if len(clean) == 0:
        return {}
    counts = clean.value_counts()
    total = len(clean)
    top_values = [
        {
            "value": str(k),
            "count": int(v),
            "percentage": round((int(v) / total) * 100, 2),
        }
        for k, v in counts.head(10).items()
    ]
    return {
        "most_frequent": str(counts.index[0]),
        "most_frequent_count": int(counts.iloc[0]),
        "cardinality": int(clean.nunique()),
        "top_categories": top_values,
    }


def _profile_date(series: pd.Series) -> dict[str, Any]:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        dt = pd.to_datetime(series, errors="coerce", format="mixed")
    valid = dt.dropna()
    if len(valid) == 0:
        return {}
    earliest = valid.min()
    latest = valid.max()
    range_days = int((latest - earliest).days)
    monthly = valid.dt.strftime("%Y-%m").value_counts().sort_index()
    distribution = [{"period": str(k), "count": int(v)} for k, v in monthly.items()]
    return {
        "earliest_date": earliest.strftime("%Y-%m-%d"),
        "latest_date": latest.strftime("%Y-%m-%d"),
        "date_range_days": range_days,
        "invalid_or_missing_count": int(dt.isna().sum()),
        "distribution": distribution[-36:],
    }


def _profile_text(series: pd.Series) -> dict[str, Any]:
    clean = series.dropna().astype(str)
    if len(clean) == 0:
        return {}
    lengths = clean.str.len()
    counts = clean.value_counts().head(8)
    return {
        "min_length": int(lengths.min()),
        "max_length": int(lengths.max()),
        "avg_length": round(float(lengths.mean()), 2),
        "common_values": [{"value": str(k), "count": int(v)} for k, v in counts.items()],
    }


def profile_column(df: pd.DataFrame, col_name: str, col_meta: dict[str, Any]) -> dict[str, Any]:
    series = df[col_name]
    total = len(df)
    non_null_count = int(series.notna().sum())
    missing_count = int(total - non_null_count)
    missing_pct = round((missing_count / total) * 100, 2) if total > 0 else 0.0
    dtype = col_meta["dtype"]

    top_raw = series.dropna().astype(str).value_counts().head(5)
    most_frequent = [{"value": str(k), "count": int(v)} for k, v in top_raw.items()]

    detail: dict[str, Any] = {
        "name": col_name,
        "dtype": dtype,
        "non_null_count": non_null_count,
        "missing_count": missing_count,
        "missing_percentage": missing_pct,
        "unique_count": int(series.nunique(dropna=True)),
        "most_frequent_values": most_frequent,
    }

    if dtype in NUMERIC_DTYPES:
        detail["numeric"] = _profile_numeric(series)
    elif dtype in DATE_DTYPES:
        detail["date"] = _profile_date(series)
    elif dtype == "categorical":
        detail["categorical"] = _profile_categorical(series)
    elif dtype == "boolean":
        detail["categorical"] = _profile_categorical(series)
    else:
        detail["text"] = _profile_text(series)

    return detail


def compute_correlations(df: pd.DataFrame, numeric_cols: list[str]) -> dict[str, Any]:
    usable: list[str] = []
    num_df = pd.DataFrame(index=df.index)
    for col in numeric_cols:
        s = pd.to_numeric(df[col], errors="coerce")
        if s.notna().sum() >= 3 and s.std(ddof=1) > 0:
            usable.append(col)
            num_df[col] = s
    if len(usable) < 2:
        return {"columns": usable, "matrix": [], "pairs": [], "note": "At least two non-constant numeric columns are required."}

    corr = num_df.corr(method="pearson")
    matrix: list[list[float | None]] = []
    pairs: list[dict[str, Any]] = []
    for i, c1 in enumerate(usable):
        row: list[float | None] = []
        for j, c2 in enumerate(usable):
            val = to_json_value(round(float(corr.iloc[i, j]), 4))
            row.append(val)
            if j > i and val is not None:
                pairs.append({"col_a": c1, "col_b": c2, "correlation": val, "abs_correlation": abs(val)})
        matrix.append(row)

    pairs.sort(key=lambda p: p["abs_correlation"], reverse=True)
    return {
        "columns": usable,
        "matrix": matrix,
        "pairs": pairs[:12],
        "note": "Pearson correlation measures linear association and does not imply causation.",
    }


def compute_dataset_profile(df: pd.DataFrame, schema: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Compute complete dataset-level and column-level deterministic profile."""
    col_schema = schema if schema is not None else infer_schema(df)
    total_rows = len(df)
    total_cols = len(df.columns)
    total_cells = max(total_rows * total_cols, 1)
    missing_cells = int(df.isna().sum().sum())
    missing_pct = round((missing_cells / total_cells) * 100, 2) if total_rows > 0 else 0.0
    duplicate_rows = int(df.duplicated().sum()) if total_rows > 0 else 0
    duplicate_pct = round((duplicate_rows / total_rows) * 100, 2) if total_rows > 0 else 0.0
    memory_bytes = int(df.memory_usage(deep=True).sum())

    counts = {
        "numeric": sum(1 for c in col_schema if c["dtype"] in NUMERIC_DTYPES),
        "categorical": sum(1 for c in col_schema if c["dtype"] == "categorical"),
        "date": sum(1 for c in col_schema if c["dtype"] in DATE_DTYPES),
        "text": sum(1 for c in col_schema if c["dtype"] == "text"),
        "boolean": sum(1 for c in col_schema if c["dtype"] == "boolean"),
        "unknown": sum(1 for c in col_schema if c["dtype"] == "unknown"),
    }

    columns = [profile_column(df, c["name"], c) for c in col_schema]
    numeric_cols = [c["name"] for c in col_schema if c["dtype"] in NUMERIC_DTYPES]
    correlations = compute_correlations(df, numeric_cols)

    total_outliers = sum(
        int(c.get("numeric", {}).get("outlier_count", 0))
        for c in columns
        if "numeric" in c
    )

    quality_score = max(0, min(100, round(100 - (missing_pct * 2.0) - (duplicate_pct * 1.5))))
    if quality_score >= 90:
        quality_label = "Strong"
    elif quality_score >= 70:
        quality_label = "Moderate"
    else:
        quality_label = "Needs cleaning"

    return {
        "summary": {
            "total_rows": total_rows,
            "total_columns": total_cols,
            "numeric_columns": counts["numeric"],
            "categorical_columns": counts["categorical"],
            "date_columns": counts["date"],
            "text_columns": counts["text"],
            "boolean_columns": counts["boolean"],
            "unknown_columns": counts["unknown"],
            "missing_value_count": missing_cells,
            "missing_value_percentage": missing_pct,
            "duplicate_row_count": duplicate_rows,
            "duplicate_percentage": duplicate_pct,
            "total_outlier_count": total_outliers,
            "memory_bytes": memory_bytes,
            "quality_score": quality_score,
            "quality_label": quality_label,
        },
        "columns": columns,
        "correlations": correlations,
    }
