"""Shared deterministic analytics engine powering Explorer, Dashboard, Charts, Ask Data, and Exports."""

from __future__ import annotations

import warnings
from typing import Any

import numpy as np
import pandas as pd

from app.core.errors import RowhouseError
from app.schemas.analytics import (
    AggregateQueryRequest,
    ChartSpecification,
    DateGranularity,
    FilterCondition,
    MetricSpec,
    RowsQueryRequest,
    SortSpec,
)
from app.services.ingestion.parser import infer_schema, to_json_value

NUMERIC_DTYPES = {"integer", "float"}
DATE_DTYPES = {"date", "datetime"}


def get_dtype_map(df: pd.DataFrame, schema: list[dict[str, Any]] | None = None) -> dict[str, str]:
    col_schema = schema if schema is not None else infer_schema(df)
    return {c["name"]: c["dtype"] for c in col_schema}


def require_columns(df: pd.DataFrame, columns: list[str]) -> None:
    missing = [col for col in columns if col not in df.columns]
    if missing:
        raise RowhouseError(
            "INVALID_COLUMN",
            f"Column not found in dataset: {', '.join(missing)}.",
            status_code=400,
            details={"missing_columns": missing, "available_columns": list(df.columns)},
        )


def _as_datetime(series: pd.Series) -> pd.Series:
    if pd.api.types.is_datetime64_any_dtype(series):
        return series
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return pd.to_datetime(series, errors="coerce", format="mixed")


def _as_numeric(series: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(series):
        return pd.to_numeric(series, errors="coerce")
    return pd.to_numeric(series, errors="coerce")


def _as_bool_series(series: pd.Series) -> pd.Series:
    if pd.api.types.is_bool_dtype(series):
        return series
    lowered = series.astype(str).str.strip().str.lower()
    result = pd.Series(pd.NA, index=series.index, dtype="boolean")
    result[lowered.isin({"true", "1", "yes"})] = True
    result[lowered.isin({"false", "0", "no"})] = False
    return result


def apply_filters(df: pd.DataFrame, filters: list[FilterCondition]) -> pd.DataFrame:
    """Apply shared AND-combined filter conditions deterministically."""
    if not filters:
        return df

    mask = pd.Series(True, index=df.index)
    for cond in filters:
        require_columns(df, [cond.column])
        series = df[cond.column]
        op = cond.operator

        if op == "is_empty":
            if pd.api.types.is_numeric_dtype(series) or pd.api.types.is_datetime64_any_dtype(series):
                cond_mask = series.isna()
            else:
                cond_mask = series.isna() | (series.astype(str).str.strip() == "")
        elif op == "is_not_empty":
            if pd.api.types.is_numeric_dtype(series) or pd.api.types.is_datetime64_any_dtype(series):
                cond_mask = series.notna()
            else:
                cond_mask = series.notna() & (series.astype(str).str.strip() != "")
        elif op == "is_true":
            cond_mask = _as_bool_series(series).fillna(False)
        elif op == "is_false":
            b = _as_bool_series(series)
            cond_mask = b.notna() & (~b.fillna(True))
        elif op in ("equals", "not_equals"):
            if cond.value is None:
                cond_mask = series.isna() if op == "equals" else series.notna()
            else:
                # Compare numerically if both parse as numbers, else case-insensitive string match
                num_s = _as_numeric(series)
                try:
                    num_val = float(cond.value)
                    if num_s.notna().sum() > 0 and not pd.api.types.is_string_dtype(series):
                        eq = num_s == num_val
                    else:
                        eq = series.astype(str).str.strip().str.lower() == str(cond.value).strip().lower()
                except (TypeError, ValueError):
                    eq = series.astype(str).str.strip().str.lower() == str(cond.value).strip().lower()
                eq = eq.fillna(False) & series.notna()
                cond_mask = eq if op == "equals" else ~eq
        elif op in ("contains", "not_contains"):
            needle = "" if cond.value is None else str(cond.value)
            contains_mask = series.notna() & series.astype(str).str.contains(needle, case=False, regex=False, na=False)
            cond_mask = contains_mask if op == "contains" else ~contains_mask
        elif op in ("gt", "lt", "gte", "lte", "between"):
            num_s = _as_numeric(series)
            try:
                val = float(cond.value)
            except (TypeError, ValueError) as exc:
                raise RowhouseError(
                    "INVALID_FILTER_VALUE",
                    f"Filter value for '{cond.column}' ({op}) must be numeric.",
                    status_code=400,
                ) from exc
            if op == "gt":
                cond_mask = num_s > val
            elif op == "lt":
                cond_mask = num_s < val
            elif op == "gte":
                cond_mask = num_s >= val
            elif op == "lte":
                cond_mask = num_s <= val
            else:
                try:
                    val_end = float(cond.value_end)
                except (TypeError, ValueError) as exc:
                    raise RowhouseError(
                        "INVALID_FILTER_VALUE",
                        f"'between' filter for '{cond.column}' requires two numeric values.",
                        status_code=400,
                    ) from exc
                cond_mask = (num_s >= val) & (num_s <= val_end)
            cond_mask = cond_mask.fillna(False)
        elif op in ("before", "after", "on"):
            dt_s = _as_datetime(series)
            target_dt = pd.to_datetime(cond.value, errors="coerce")
            if pd.isna(target_dt):
                raise RowhouseError(
                    "INVALID_FILTER_VALUE",
                    f"Date filter value for '{cond.column}' is not a valid date.",
                    status_code=400,
                )
            if op == "before":
                cond_mask = dt_s < target_dt
            elif op == "after":
                cond_mask = dt_s > target_dt
            else:
                cond_mask = dt_s.dt.normalize() == target_dt.normalize()
            cond_mask = cond_mask.fillna(False)
        else:
            raise RowhouseError(
                "INVALID_FILTER_OPERATOR",
                f"Unsupported filter operator '{op}'.",
                status_code=400,
            )

        mask &= cond_mask

    return df.loc[mask].copy()


def apply_search(df: pd.DataFrame, search: str) -> pd.DataFrame:
    """Case-insensitive substring search across all columns."""
    needle = search.strip()
    if not needle or len(df) == 0:
        return df
    mask = pd.Series(False, index=df.index)
    for col in df.columns:
        mask |= df[col].astype(str).str.contains(needle, case=False, regex=False, na=False)
    return df.loc[mask].copy()


def apply_sort(df: pd.DataFrame, sort_specs: list[SortSpec]) -> pd.DataFrame:
    """Apply deterministic multi-column sorting."""
    if not sort_specs or len(df) == 0:
        return df
    cols = [s.column for s in sort_specs]
    require_columns(df, cols)
    ascending = [s.direction == "asc" for s in sort_specs]
    return df.sort_values(by=cols, ascending=ascending, na_position="last", kind="mergesort")


def query_rows(df: pd.DataFrame, req: RowsQueryRequest) -> dict[str, Any]:
    """Execute server-side filtered, searched, sorted, paginated table query."""
    total_rows = len(df)
    filtered = apply_filters(df, req.filters)
    filtered = apply_search(filtered, req.search)
    filtered = apply_sort(filtered, req.sort)
    filtered_rows = len(filtered)

    if req.columns:
        require_columns(df, req.columns)
        selected_cols = req.columns
    else:
        selected_cols = list(df.columns)

    start = (req.page - 1) * req.page_size
    end = start + req.page_size
    page_df = filtered.iloc[start:end][selected_cols]

    rows = [
        {col: to_json_value(val) for col, val in zip(selected_cols, row, strict=False)}
        for row in page_df.itertuples(index=False, name=None)
    ]

    total_pages = max(1, (filtered_rows + req.page_size - 1) // req.page_size)
    return {
        "columns": selected_cols,
        "rows": rows,
        "page": req.page,
        "page_size": req.page_size,
        "total_rows": total_rows,
        "filtered_rows": filtered_rows,
        "total_pages": total_pages,
    }


def _bucket_dates(series: pd.Series, granularity: DateGranularity) -> pd.Series:
    dt = _as_datetime(series)
    if granularity == "year":
        return dt.dt.strftime("%Y")
    if granularity == "quarter":
        q = dt.dt.quarter
        y = dt.dt.year
        return np.where(dt.notna(), y.astype("Int64").astype(str) + "-Q" + q.astype("Int64").astype(str), None)
    if granularity == "month":
        return dt.dt.strftime("%Y-%m")
    if granularity == "week":
        iso = dt.dt.isocalendar()
        return np.where(
            dt.notna(),
            iso["year"].astype("Int64").astype(str) + "-W" + iso["week"].astype("Int64").astype(str).str.zfill(2),
            None,
        )
    return dt.dt.strftime("%Y-%m-%d")


def _compute_single_metric(series: pd.Series | None, aggregation: str, row_count: int) -> Any:
    if aggregation == "count":
        return int(row_count if series is None else series.notna().sum())
    if series is None:
        raise RowhouseError("INVALID_AGGREGATION", f"Aggregation '{aggregation}' requires a column.")
    if aggregation == "distinct_count":
        return int(series.nunique(dropna=True))

    num_s = _as_numeric(series).dropna()
    if len(num_s) == 0:
        return None
    if aggregation == "sum":
        return to_json_value(round(float(num_s.sum()), 4))
    if aggregation == "avg":
        return to_json_value(round(float(num_s.mean()), 4))
    if aggregation == "min":
        return to_json_value(round(float(num_s.min()), 4))
    if aggregation == "max":
        return to_json_value(round(float(num_s.max()), 4))
    if aggregation == "median":
        return to_json_value(round(float(num_s.median()), 4))
    raise RowhouseError("INVALID_AGGREGATION", f"Unsupported aggregation '{aggregation}'.")


def _metric_alias(metric: MetricSpec) -> str:
    if metric.alias and metric.alias.strip():
        return metric.alias.strip()
    if metric.aggregation == "count" and not metric.column:
        return "count"
    col = metric.column or "value"
    return f"{metric.aggregation}_{col}"


def validate_metric_compatibility(metric: MetricSpec, dtype_map: dict[str, str]) -> None:
    if metric.aggregation == "count" and not metric.column:
        return
    if not metric.column:
        raise RowhouseError(
            "MISSING_COLUMN",
            f"Aggregation '{metric.aggregation}' requires selecting a column.",
            status_code=400,
        )
    if metric.column not in dtype_map:
        raise RowhouseError(
            "INVALID_COLUMN",
            f"Column '{metric.column}' does not exist in this dataset.",
            status_code=400,
        )
    if metric.aggregation in ("sum", "avg", "median"):
        if dtype_map[metric.column] not in NUMERIC_DTYPES:
            raise RowhouseError(
                "INCOMPATIBLE_AGGREGATION",
                f"Aggregation '{metric.aggregation}' requires a numeric column, but '{metric.column}' is {dtype_map[metric.column]}.",
                status_code=400,
            )


def execute_aggregation(
    df: pd.DataFrame,
    req: AggregateQueryRequest,
    schema: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Run validated deterministic grouped aggregation."""
    dtype_map = get_dtype_map(df, schema)
    if req.group_by:
        require_columns(df, req.group_by)
    if req.date_column:
        require_columns(df, [req.date_column])
    for metric in req.metrics:
        validate_metric_compatibility(metric, dtype_map)

    filtered = apply_filters(df, req.filters)
    working = filtered.copy()

    group_cols: list[str] = list(req.group_by)
    if req.date_column:
        gran = req.date_granularity or "month"
        bucket_col = f"{req.date_column}__{gran}"
        working[bucket_col] = _bucket_dates(working[req.date_column], gran)
        if bucket_col not in group_cols:
            group_cols.insert(0, bucket_col)

    # Ensure unique metric aliases
    aliases: list[str] = []
    used: set[str] = set(group_cols)
    for m in req.metrics:
        base = _metric_alias(m)
        alias = base
        idx = 2
        while alias in used:
            alias = f"{base}_{idx}"
            idx += 1
        used.add(alias)
        aliases.append(alias)

    if not group_cols:
        row: dict[str, Any] = {}
        for metric, alias in zip(req.metrics, aliases, strict=False):
            series = working[metric.column] if metric.column else None
            row[alias] = _compute_single_metric(series, metric.aggregation, len(working))
        return {
            "columns": aliases,
            "rows": [row],
            "group_by": [],
            "metrics": aliases,
            "filtered_rows": len(filtered),
        }

    records: list[dict[str, Any]] = []
    if len(working) > 0:
        grouped = working.groupby(group_cols, dropna=False, sort=True)
        for keys, grp in grouped:
            key_tuple = keys if isinstance(keys, tuple) else (keys,)
            record: dict[str, Any] = {}
            for col, key in zip(group_cols, key_tuple, strict=False):
                out_key = req.date_column if (req.date_column and col == f"{req.date_column}__{req.date_granularity or 'month'}") else col
                record[out_key] = to_json_value(key)
            for metric, alias in zip(req.metrics, aliases, strict=False):
                series = grp[metric.column] if metric.column else None
                record[alias] = _compute_single_metric(series, metric.aggregation, len(grp))
            records.append(record)

    out_group_cols = [
        req.date_column if (req.date_column and col == f"{req.date_column}__{req.date_granularity or 'month'}") else col
        for col in group_cols
    ]
    result_df = pd.DataFrame(records) if records else pd.DataFrame(columns=out_group_cols + aliases)
    if req.sort:
        valid_sort = [s for s in req.sort if s.column in result_df.columns]
        if valid_sort:
            result_df = result_df.sort_values(
                by=[s.column for s in valid_sort],
                ascending=[s.direction == "asc" for s in valid_sort],
                na_position="last",
                kind="mergesort",
            )
    result_df = result_df.head(req.limit)
    out_cols = out_group_cols + aliases
    rows = [
        {c: to_json_value(v) for c, v in zip(out_cols, r, strict=False)}
        for r in result_df[out_cols].itertuples(index=False, name=None)
    ]
    return {
        "columns": out_cols,
        "rows": rows,
        "group_by": out_group_cols,
        "metrics": aliases,
        "filtered_rows": len(filtered),
    }


def compute_chart_data(
    df: pd.DataFrame,
    spec: ChartSpecification,
    extra_filters: list[FilterCondition] | None = None,
    schema: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Validate a ChartSpecification and compute renderable Recharts data."""
    dtype_map = get_dtype_map(df, schema)
    combined_filters = list(spec.filters) + list(extra_filters or [])
    filtered = apply_filters(df, combined_filters)

    if spec.chart_type == "histogram":
        if not spec.x or spec.x not in dtype_map:
            raise RowhouseError("INVALID_CHART_SPEC", "Histogram requires selecting a numeric column.")
        if dtype_map[spec.x] not in NUMERIC_DTYPES:
            raise RowhouseError(
                "INCOMPATIBLE_COLUMN_TYPE",
                f"Histogram requires a numeric column, but '{spec.x}' is {dtype_map[spec.x]}.",
            )
        vals = _as_numeric(filtered[spec.x]).dropna().to_numpy(dtype=float)
        if len(vals) == 0:
            return {"spec": spec.model_dump(), "data": [], "series": ["count"], "x_key": "bin", "y_key": "count", "filtered_rows": len(filtered)}
        counts, edges = np.histogram(vals, bins=spec.bins)
        data = [
            {
                "bin": f"{edges[i]:.1f}–{edges[i + 1]:.1f}",
                "range_start": round(float(edges[i]), 4),
                "range_end": round(float(edges[i + 1]), 4),
                "count": int(counts[i]),
            }
            for i in range(len(counts))
        ]
        return {
            "spec": spec.model_dump(),
            "data": data,
            "series": ["count"],
            "x_key": "bin",
            "y_key": "count",
            "filtered_rows": len(filtered),
        }

    if spec.chart_type == "scatter":
        if not spec.x or not spec.y:
            raise RowhouseError("INVALID_CHART_SPEC", "Scatter plot requires both X and Y numeric columns.")
        require_columns(df, [spec.x, spec.y])
        if dtype_map[spec.x] not in NUMERIC_DTYPES or dtype_map[spec.y] not in NUMERIC_DTYPES:
            raise RowhouseError("INCOMPATIBLE_COLUMN_TYPE", "Scatter plot requires two numeric columns.")
        sub = filtered[[spec.x, spec.y] + ([spec.group_by] if spec.group_by and spec.group_by in df.columns else [])].copy()
        sub[spec.x] = _as_numeric(sub[spec.x])
        sub[spec.y] = _as_numeric(sub[spec.y])
        sub = sub.dropna(subset=[spec.x, spec.y]).head(min(spec.limit * 15, 600))
        data = [
            {
                "x": to_json_value(row[spec.x]),
                "y": to_json_value(row[spec.y]),
                "group": to_json_value(row[spec.group_by]) if spec.group_by and spec.group_by in sub.columns else "All",
            }
            for _, row in sub.iterrows()
        ]
        return {
            "spec": spec.model_dump(),
            "data": data,
            "series": ["y"],
            "x_key": "x",
            "y_key": "y",
            "filtered_rows": len(filtered),
        }

    # Bar, horizontal_bar, line, area, donut
    if not spec.x or spec.x not in dtype_map:
        raise RowhouseError("INVALID_CHART_SPEC", "Please select a valid X-axis / category column.")

    is_date_x = dtype_map[spec.x] in DATE_DTYPES
    gran = spec.date_granularity or ("month" if is_date_x else None)

    if spec.aggregation == "count" and not spec.y:
        metric = MetricSpec(column=None, aggregation="count", alias="value")
    elif spec.y:
        metric = MetricSpec(column=spec.y, aggregation=spec.aggregation, alias="value")
    else:
        metric = MetricSpec(column=None, aggregation="count", alias="value")

    validate_metric_compatibility(metric, dtype_map)

    if spec.chart_type == "donut" and spec.y and dtype_map[spec.y] in NUMERIC_DTYPES:
        y_vals = _as_numeric(filtered[spec.y]).dropna()
        if len(y_vals) > 0 and spec.aggregation in ("sum", "avg", "min") and (y_vals < 0).any():
            raise RowhouseError(
                "INCOMPATIBLE_VALUES",
                f"Donut chart requires non-negative values, but '{spec.y}' contains negative numbers. Try a bar chart instead.",
            )

    working = filtered.copy()
    if is_date_x and gran:
        working["_x_bucket"] = _bucket_dates(working[spec.x], gran)
        x_col = "_x_bucket"
    else:
        x_col = spec.x

    # Grouped multi-series chart
    if spec.group_by and spec.group_by in df.columns and spec.group_by != spec.x and spec.chart_type in ("bar", "line", "area"):
        top_groups = (
            working[spec.group_by]
            .fillna("(Empty)")
            .astype(str)
            .value_counts()
            .head(6)
            .index.tolist()
        )
        working["_g"] = working[spec.group_by].fillna("(Empty)").astype(str)
        working = working[working["_g"].isin(top_groups)]
        pivoted: dict[str, dict[str, Any]] = {}
        for (xk, gk), grp in working.groupby([x_col, "_g"], dropna=False):
            label = "(Empty)" if pd.isna(xk) else str(to_json_value(xk))
            entry = pivoted.setdefault(label, {"name": label})
            series = grp[metric.column] if metric.column else None
            entry[str(gk)] = _compute_single_metric(series, metric.aggregation, len(grp))
        data = list(pivoted.values())
        if is_date_x:
            data.sort(key=lambda r: str(r["name"]))
        data = data[: spec.limit]
        return {
            "spec": spec.model_dump(),
            "data": data,
            "series": top_groups,
            "x_key": "name",
            "y_key": top_groups[0] if top_groups else "value",
            "filtered_rows": len(filtered),
        }

    records: list[dict[str, Any]] = []
    if len(working) > 0:
        for xk, grp in working.groupby(x_col, dropna=False):
            label = "(Empty)" if pd.isna(xk) else str(to_json_value(xk))
            series = grp[metric.column] if metric.column else None
            val = _compute_single_metric(series, metric.aggregation, len(grp))
            if spec.chart_type == "donut" and val is not None and float(val) < 0:
                continue
            records.append({"name": label, "value": val if val is not None else 0})

    if is_date_x or spec.sort == "label_asc":
        records.sort(key=lambda r: str(r["name"]))
    elif spec.sort == "label_desc":
        records.sort(key=lambda r: str(r["name"]), reverse=True)
    elif spec.sort in ("asc", "value_asc"):
        records.sort(key=lambda r: float(r["value"] or 0))
    elif spec.sort in ("desc", "value_desc"):
        records.sort(key=lambda r: float(r["value"] or 0), reverse=True)

    records = records[: spec.limit]
    return {
        "spec": spec.model_dump(),
        "data": records,
        "series": ["value"],
        "x_key": "name",
        "y_key": "value",
        "filtered_rows": len(filtered),
    }
