"""CSV and Excel ingestion, schema inference, and version snapshot I/O."""

from __future__ import annotations

import csv
import io
import math
import warnings
from pathlib import Path
from typing import Any

import numpy as np
import openpyxl
import pandas as pd

from app.core.config import get_settings
from app.core.errors import RowhouseError

SUPPORTED_EXTENSIONS = {".csv", ".xlsx"}


def to_json_value(val: Any) -> Any:
    """Convert numpy/pandas scalars and NaN/Inf to strict JSON-safe Python values."""
    if val is None:
        return None
    if isinstance(val, (float, np.floating)):
        fval = float(val)
        return None if (math.isnan(fval) or math.isinf(fval)) else fval
    if isinstance(val, (int, np.integer)):
        return int(val)
    if isinstance(val, (bool, np.bool_)):
        return bool(val)
    if isinstance(val, pd.Timestamp):
        if pd.isna(val):
            return None
        if val.hour == 0 and val.minute == 0 and val.second == 0 and val.microsecond == 0:
            return val.strftime("%Y-%m-%d")
        return val.isoformat()
    try:
        if pd.isna(val):
            return None
    except (TypeError, ValueError):
        pass
    return str(val)


def deduplicate_columns(raw_columns: list[Any]) -> list[str]:
    """Ensure every column has a non-empty unique string name."""
    seen: dict[str, int] = {}
    result: list[str] = []
    for idx, raw in enumerate(raw_columns):
        name = "" if raw is None else str(raw).strip()
        if not name or name.startswith("Unnamed:"):
            name = f"column_{idx + 1}"
        count = seen.get(name, 0)
        if count == 0:
            seen[name] = 1
            result.append(name)
        else:
            candidate = f"{name}_{count + 1}"
            while candidate in seen:
                count += 1
                candidate = f"{name}_{count + 1}"
            seen[name] = count + 1
            seen[candidate] = 1
            result.append(candidate)
    return result


def detect_delimiter(sample_text: str) -> str:
    """Safely detect a common CSV delimiter."""
    lines = [line for line in sample_text.splitlines()[:20] if line.strip()]
    if not lines:
        return ","
    try:
        dialect = csv.Sniffer().sniff("\n".join(lines), delimiters=",;\t|")
        return dialect.delimiter
    except csv.Error:
        counts = {delim: lines[0].count(delim) for delim in (",", ";", "\t", "|")}
        best = max(counts, key=counts.get)  # type: ignore[arg-type]
        return best if counts[best] > 0 else ","


def list_excel_sheets(path: Path) -> list[str]:
    """Return sheet names from an XLSX workbook without reading full data."""
    try:
        workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
        try:
            sheets = list(workbook.sheetnames)
        finally:
            workbook.close()
    except Exception as exc:
        raise RowhouseError(
            "INVALID_EXCEL",
            "Could not open the Excel workbook. Verify that the file is a valid .xlsx file.",
            status_code=400,
        ) from exc
    if not sheets:
        raise RowhouseError("EMPTY_WORKBOOK", "The Excel workbook contains no sheets.", status_code=400)
    return sheets


def parse_file_to_dataframe(path: Path, selected_sheet: str | None = None) -> tuple[pd.DataFrame, str | None]:
    """Parse a CSV or XLSX file into a cleaned Pandas DataFrame."""
    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise RowhouseError(
            "UNSUPPORTED_FILE_TYPE",
            f"Unsupported file format '{ext}'. Please upload a .csv or .xlsx file.",
            status_code=400,
        )

    settings = get_settings()
    if ext == ".csv":
        try:
            raw_bytes = path.read_bytes()
        except OSError as exc:
            raise RowhouseError("FILE_READ_ERROR", "Could not read the uploaded file.", status_code=400) from exc

        if not raw_bytes.strip():
            raise RowhouseError("EMPTY_DATASET", "The uploaded CSV file is empty.", status_code=400)

        try:
            text = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError:
            try:
                text = raw_bytes.decode("latin-1")
            except UnicodeDecodeError as exc:
                raise RowhouseError(
                    "ENCODING_ERROR",
                    "Could not decode the CSV file. Save it as UTF-8 and try again.",
                    status_code=400,
                ) from exc

        delimiter = detect_delimiter(text)
        try:
            df = pd.read_csv(
                io.StringIO(text),
                sep=delimiter,
                dtype_backend="numpy_nullable",
                keep_default_na=True,
                skip_blank_lines=True,
                low_memory=False,
            )
        except Exception as exc:
            raise RowhouseError(
                "CSV_PARSE_ERROR",
                "Could not parse the CSV file. Check for malformed quotes or delimiters.",
                status_code=400,
            ) from exc
        sheet_used = None
    else:
        sheets = list_excel_sheets(path)
        sheet_used = selected_sheet or sheets[0]
        if sheet_used not in sheets:
            raise RowhouseError(
                "INVALID_SHEET",
                f"Sheet '{sheet_used}' does not exist in this workbook.",
                status_code=400,
                details={"available_sheets": sheets},
            )
        try:
            df = pd.read_excel(path, sheet_name=sheet_used, engine="openpyxl")
        except Exception as exc:
            raise RowhouseError(
                "EXCEL_PARSE_ERROR",
                f"Could not read sheet '{sheet_used}' from the Excel workbook.",
                status_code=400,
            ) from exc

    # Remove completely blank rows
    df = df.dropna(how="all").reset_index(drop=True)
    if df.columns.empty:
        raise RowhouseError("EMPTY_DATASET", "The selected dataset contains no columns.", status_code=400)
    if len(df) == 0:
        raise RowhouseError("EMPTY_DATASET", "The selected dataset or sheet contains no data rows.", status_code=400)
    if len(df) > settings.max_dataset_rows:
        raise RowhouseError(
            "DATASET_TOO_LARGE",
            f"Dataset has {len(df):,} rows, which exceeds the configured limit of {settings.max_dataset_rows:,} rows.",
            status_code=400,
        )

    df.columns = deduplicate_columns(list(df.columns))
    return df, sheet_used


def infer_column_dtype(series: pd.Series) -> str:
    """Infer Rowhouse semantic data type for a column."""
    non_null = series.dropna()
    if len(non_null) == 0:
        return "unknown"

    if pd.api.types.is_bool_dtype(non_null):
        return "boolean"

    if pd.api.types.is_integer_dtype(non_null):
        return "integer"

    if pd.api.types.is_float_dtype(non_null):
        # If every non-null float is mathematically an integer, keep integer only if originally int
        return "float"

    if pd.api.types.is_datetime64_any_dtype(non_null):
        has_time = bool(((non_null.dt.hour != 0) | (non_null.dt.minute != 0) | (non_null.dt.second != 0)).any())
        return "datetime" if has_time else "date"

    # Attempt coercion from strings/objects
    str_vals = non_null.astype(str).str.strip()
    str_vals = str_vals[str_vals != ""]
    if len(str_vals) == 0:
        return "unknown"

    lowered = str_vals.str.lower()
    if lowered.isin({"true", "false", "yes", "no"}).all() and lowered.nunique() <= 2:
        return "boolean"

    numeric_attempt = pd.to_numeric(str_vals, errors="coerce")
    if numeric_attempt.notna().mean() >= 0.95:
        valid_nums = numeric_attempt.dropna()
        if len(valid_nums) > 0 and (valid_nums % 1 == 0).all() and not str_vals.str.contains(r"\.").any():
            return "integer"
        return "float"

    # Avoid parsing plain small numbers or arbitrary words as dates
    sample_str = str_vals.head(200)
    looks_date_like = sample_str.str.contains(r"[-/T:]", regex=True).mean() >= 0.8
    if looks_date_like:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            parsed_dates = pd.to_datetime(sample_str, errors="coerce", format="mixed")
        if parsed_dates.notna().mean() >= 0.9:
            full_parsed = pd.to_datetime(str_vals, errors="coerce", format="mixed")
            valid_dt = full_parsed.dropna()
            has_time = bool(((valid_dt.dt.hour != 0) | (valid_dt.dt.minute != 0) | (valid_dt.dt.second != 0)).any())
            return "datetime" if has_time else "date"

    unique_count = str_vals.nunique(dropna=True)
    ratio = unique_count / max(len(str_vals), 1)
    avg_len = str_vals.str.len().mean()
    if unique_count <= 50 and ratio <= 0.5 and avg_len <= 64:
        return "categorical"
    return "text"


def infer_schema(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Build JSON-serializable column schema metadata."""
    total = len(df)
    schema: list[dict[str, Any]] = []
    for col in df.columns:
        series = df[col]
        non_null_count = int(series.notna().sum())
        missing_count = int(total - non_null_count)
        dtype = infer_column_dtype(series)
        unique_count = int(series.nunique(dropna=True))
        samples = [to_json_value(v) for v in series.dropna().head(5).tolist()]
        schema.append(
            {
                "name": str(col),
                "dtype": dtype,
                "nullable": missing_count > 0,
                "non_null_count": non_null_count,
                "missing_count": missing_count,
                "unique_count": unique_count,
                "sample_values": samples,
            }
        )
    return schema


def save_version_dataframe(df: pd.DataFrame, path: Path) -> None:
    """Persist a dataset version snapshot as UTF-8 CSV."""
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8")


def load_version_dataframe(path: Path) -> pd.DataFrame:
    """Load a persisted dataset version snapshot into a DataFrame."""
    if not path.is_file():
        raise RowhouseError(
            "VERSION_FILE_MISSING",
            "The dataset version file could not be found in storage.",
            status_code=404,
        )
    return pd.read_csv(path, low_memory=False)
