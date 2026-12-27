"""Deterministic data cleaning engine with non-mutating previews."""

from __future__ import annotations

import warnings
from typing import Any

import pandas as pd

from app.core.errors import RowhouseError
from app.schemas.resources import CleaningRequest
from app.services.analytics.engine import apply_filters, require_columns
from app.services.ingestion.parser import to_json_value

OPERATION_LABELS: dict[str, str] = {
    "remove_duplicates": "Remove duplicate rows",
    "drop_missing_rows": "Remove rows with missing values",
    "drop_high_missing_columns": "Remove columns above missing threshold",
    "fill_mean": "Fill missing values with mean",
    "fill_median": "Fill missing values with median",
    "fill_mode": "Fill missing values with mode",
    "fill_custom": "Fill missing values with custom value",
    "rename_column": "Rename column",
    "drop_columns": "Remove selected columns",
    "trim_whitespace": "Trim whitespace",
    "text_lower": "Convert text to lowercase",
    "text_upper": "Convert text to uppercase",
    "text_title": "Convert text to title case",
    "convert_type": "Convert column data type",
    "parse_dates": "Parse date column",
    "remove_outliers": "Remove numeric outliers (IQR)",
    "remove_filtered_rows": "Remove matching rows",
}


def execute_cleaning(df: pd.DataFrame, req: CleaningRequest) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Apply a cleaning operation to a copy of the DataFrame and return result + summary."""
    result = df.copy()
    op = req.operation
    params = req.parameters
    before_rows = len(df)
    before_cols = len(df.columns)
    before_missing = int(df.isna().sum().sum())
    affected_rows = 0
    summary = ""
    changed_columns: list[str] = []

    if op == "remove_duplicates":
        subset = req.columns if req.columns else None
        if subset:
            require_columns(result, subset)
        keep = str(params.get("keep", "first"))
        if keep not in ("first", "last"):
            keep = "first"
        dup_mask = result.duplicated(subset=subset, keep=keep)
        affected_rows = int(dup_mask.sum())
        result = result.loc[~dup_mask].reset_index(drop=True)
        summary = f"Removed {affected_rows:,} duplicate rows."

    elif op == "drop_missing_rows":
        subset = req.columns if req.columns else None
        if subset:
            require_columns(result, subset)
        mask = result[subset].isna().any(axis=1) if subset else result.isna().any(axis=1)
        affected_rows = int(mask.sum())
        result = result.loc[~mask].reset_index(drop=True)
        summary = f"Removed {affected_rows:,} rows containing missing values."

    elif op == "drop_high_missing_columns":
        threshold = float(params.get("threshold_pct", 50))
        if not (0 < threshold <= 100):
            raise RowhouseError("INVALID_PARAMETER", "Missing threshold must be between 1 and 100%.")
        to_drop = [
            col for col in result.columns if (result[col].isna().mean() * 100) >= threshold
        ]
        if len(to_drop) == len(result.columns):
            raise RowhouseError("INVALID_OPERATION", "Threshold would remove every column in the dataset.")
        result = result.drop(columns=to_drop)
        changed_columns = to_drop
        summary = (
            f"Removed {len(to_drop)} column(s) with at least {threshold:g}% missing values: {', '.join(to_drop)}."
            if to_drop
            else f"No columns met or exceeded the {threshold:g}% missing threshold."
        )

    elif op in ("fill_mean", "fill_median"):
        if not req.columns:
            raise RowhouseError("MISSING_COLUMN", "Select at least one numeric column to fill.")
        require_columns(result, req.columns)
        for col in req.columns:
            nums = pd.to_numeric(result[col], errors="coerce")
            if nums.notna().sum() == 0:
                raise RowhouseError("INVALID_COLUMN_TYPE", f"Column '{col}' has no numeric values.")
            fill_val = float(nums.mean()) if op == "fill_mean" else float(nums.median())
            missing_mask = result[col].isna()
            count = int(missing_mask.sum())
            affected_rows += count
            if count > 0:
                result.loc[missing_mask, col] = round(fill_val, 4)
            changed_columns.append(col)
        summary = f"Filled {affected_rows:,} missing cell(s) using the column {'mean' if op == 'fill_mean' else 'median'}."

    elif op == "fill_mode":
        if not req.columns:
            raise RowhouseError("MISSING_COLUMN", "Select at least one column to fill.")
        require_columns(result, req.columns)
        for col in req.columns:
            modes = result[col].dropna().mode()
            if modes.empty:
                continue
            fill_val = modes.iloc[0]
            missing_mask = result[col].isna()
            count = int(missing_mask.sum())
            affected_rows += count
            if count > 0:
                result.loc[missing_mask, col] = fill_val
            changed_columns.append(col)
        summary = f"Filled {affected_rows:,} missing cell(s) with the most frequent value."

    elif op == "fill_custom":
        if not req.columns:
            raise RowhouseError("MISSING_COLUMN", "Select at least one column to fill.")
        require_columns(result, req.columns)
        if "value" not in params:
            raise RowhouseError("INVALID_PARAMETER", "Provide a custom fill value.")
        fill_val = params["value"]
        for col in req.columns:
            missing_mask = result[col].isna()
            count = int(missing_mask.sum())
            affected_rows += count
            if count > 0:
                result[col] = result[col].astype(object)
                result.loc[missing_mask, col] = fill_val
            changed_columns.append(col)
        summary = f"Filled {affected_rows:,} missing cell(s) with '{fill_val}'."

    elif op == "rename_column":
        if len(req.columns) != 1:
            raise RowhouseError("INVALID_PARAMETER", "Select exactly one column to rename.")
        old_name = req.columns[0]
        new_name = str(params.get("new_name", "")).strip()
        require_columns(result, [old_name])
        if not new_name:
            raise RowhouseError("INVALID_PARAMETER", "Enter a new column name.")
        if new_name != old_name and new_name in result.columns:
            raise RowhouseError("DUPLICATE_COLUMN", f"Column '{new_name}' already exists.")
        result = result.rename(columns={old_name: new_name})
        changed_columns = [new_name]
        summary = f"Renamed column '{old_name}' to '{new_name}'."

    elif op == "drop_columns":
        if not req.columns:
            raise RowhouseError("MISSING_COLUMN", "Select at least one column to remove.")
        require_columns(result, req.columns)
        if len(set(req.columns)) >= len(result.columns):
            raise RowhouseError("INVALID_OPERATION", "Cannot remove every column in the dataset.")
        result = result.drop(columns=req.columns)
        changed_columns = list(req.columns)
        summary = f"Removed {len(req.columns)} column(s): {', '.join(req.columns)}."

    elif op in ("trim_whitespace", "text_lower", "text_upper", "text_title"):
        if not req.columns:
            raise RowhouseError("MISSING_COLUMN", "Select at least one column to transform.")
        require_columns(result, req.columns)
        for col in req.columns:
            non_null = result[col].notna()
            before_s = result.loc[non_null, col].astype(str)
            if op == "trim_whitespace":
                after_s = before_s.str.strip()
            elif op == "text_lower":
                after_s = before_s.str.lower()
            elif op == "text_upper":
                after_s = before_s.str.upper()
            else:
                after_s = before_s.str.title()
            affected_rows += int((before_s != after_s).sum())
            result[col] = result[col].astype(object)
            result.loc[non_null, col] = after_s
            changed_columns.append(col)
        summary = f"{OPERATION_LABELS[op]} updated {affected_rows:,} value(s) across {len(req.columns)} column(s)."

    elif op == "convert_type":
        if len(req.columns) != 1:
            raise RowhouseError("INVALID_PARAMETER", "Select exactly one column to convert.")
        col = req.columns[0]
        require_columns(result, [col])
        target_type = str(params.get("target_type", "")).lower()
        if target_type == "integer":
            conv = pd.to_numeric(result[col], errors="coerce")
            affected_rows = int((conv.isna() & result[col].notna()).sum())
            result[col] = conv.round().astype("Int64")
        elif target_type == "float":
            conv = pd.to_numeric(result[col], errors="coerce")
            affected_rows = int((conv.isna() & result[col].notna()).sum())
            result[col] = conv
        elif target_type == "string":
            result[col] = result[col].where(result[col].isna(), result[col].astype(str))
        elif target_type == "boolean":
            lowered = result[col].astype(str).str.strip().str.lower()
            conv = pd.Series(pd.NA, index=result.index, dtype="boolean")
            conv[lowered.isin({"true", "1", "yes", "y"})] = True
            conv[lowered.isin({"false", "0", "no", "n"})] = False
            affected_rows = int((conv.isna() & result[col].notna()).sum())
            result[col] = conv
        elif target_type == "date":
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                parsed = pd.to_datetime(result[col], errors="coerce", format="mixed")
            affected_rows = int((parsed.isna() & result[col].notna()).sum())
            result[col] = parsed.dt.strftime("%Y-%m-%d").where(parsed.notna(), None)
        else:
            raise RowhouseError(
                "INVALID_PARAMETER",
                "Target type must be one of: integer, float, string, boolean, date.",
            )
        changed_columns = [col]
        summary = f"Converted '{col}' to {target_type} ({affected_rows:,} value(s) became empty due to conversion failure)."

    elif op == "parse_dates":
        if not req.columns:
            raise RowhouseError("MISSING_COLUMN", "Select at least one date column to parse.")
        require_columns(result, req.columns)
        invalid_policy = str(params.get("invalid_policy", "null"))
        for col in req.columns:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                parsed = pd.to_datetime(result[col], errors="coerce", format="mixed")
            invalid_mask = parsed.isna() & result[col].notna()
            affected_rows += int(invalid_mask.sum())
            formatted = parsed.dt.strftime("%Y-%m-%d")
            result[col] = formatted.where(parsed.notna(), None)
            if invalid_policy == "drop" and invalid_mask.any():
                result = result.loc[~invalid_mask].reset_index(drop=True)
            changed_columns.append(col)
        summary = f"Parsed {len(req.columns)} date column(s); {affected_rows:,} invalid date value(s) handled ({invalid_policy})."

    elif op == "remove_outliers":
        if len(req.columns) != 1:
            raise RowhouseError("INVALID_PARAMETER", "Select one numeric column for outlier removal.")
        col = req.columns[0]
        require_columns(result, [col])
        multiplier = float(params.get("multiplier", 1.5))
        if multiplier <= 0 or multiplier > 10:
            raise RowhouseError("INVALID_PARAMETER", "IQR multiplier must be between 0.1 and 10.")
        nums = pd.to_numeric(result[col], errors="coerce")
        valid = nums.dropna()
        if len(valid) < 4:
            raise RowhouseError("INVALID_OPERATION", f"Column '{col}' does not have enough numeric rows to compute IQR.")
        q1 = float(valid.quantile(0.25))
        q3 = float(valid.quantile(0.75))
        iqr = q3 - q1
        lower = q1 - multiplier * iqr
        upper = q3 + multiplier * iqr
        outlier_mask = nums.notna() & ((nums < lower) | (nums > upper))
        affected_rows = int(outlier_mask.sum())
        result = result.loc[~outlier_mask].reset_index(drop=True)
        changed_columns = [col]
        summary = f"Removed {affected_rows:,} outlier row(s) in '{col}' outside [{lower:,.2f}, {upper:,.2f}] (IQR × {multiplier:g})."

    elif op == "remove_filtered_rows":
        if not req.filters:
            raise RowhouseError("INVALID_PARAMETER", "Add at least one filter condition matching the rows to remove.")
        matched = apply_filters(result, req.filters)
        affected_rows = len(matched)
        result = result.drop(index=matched.index).reset_index(drop=True)
        summary = f"Removed {affected_rows:,} row(s) matching the active filters."

    else:
        raise RowhouseError("INVALID_OPERATION", f"Unsupported cleaning operation '{op}'.")

    after_rows = len(result)
    after_cols = len(result.columns)
    after_missing = int(result.isna().sum().sum())

    preview_cols = list(result.columns[:12])
    preview_rows = [
        {c: to_json_value(v) for c, v in zip(preview_cols, r, strict=False)}
        for r in result[preview_cols].head(8).itertuples(index=False, name=None)
    ]

    meta = {
        "operation": op,
        "operation_label": OPERATION_LABELS[op],
        "affected_rows": affected_rows,
        "summary": summary,
        "changed_columns": changed_columns,
        "before": {
            "row_count": before_rows,
            "column_count": before_cols,
            "missing_count": before_missing,
        },
        "after": {
            "row_count": after_rows,
            "column_count": after_cols,
            "missing_count": after_missing,
        },
        "preview_columns": preview_cols,
        "preview_rows": preview_rows,
    }
    return result, meta
