"""Safe CSV export helpers with spreadsheet formula injection mitigation."""

from __future__ import annotations

import csv
import io
from typing import Any

import pandas as pd

from app.services.ingestion.parser import to_json_value

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_csv_cell(value: Any) -> Any:
    """Neutralize spreadsheet formula prefixes in exported string values."""
    clean = to_json_value(value)
    if clean is None or isinstance(clean, (int, float, bool)):
        return clean
    text = str(clean)
    if text and text[0] in _FORMULA_PREFIXES:
        return "'" + text
    return text


def dataframe_to_safe_csv(df: pd.DataFrame) -> bytes:
    """Serialize a DataFrame to UTF-8 CSV bytes with formula-injection protection."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow([sanitize_csv_cell(col) for col in df.columns])
    for row in df.itertuples(index=False, name=None):
        writer.writerow([sanitize_csv_cell(v) for v in row])
    return buf.getvalue().encode("utf-8")


def records_to_safe_csv(columns: list[str], rows: list[dict[str, Any]]) -> bytes:
    """Serialize computed table/chart records to safe UTF-8 CSV bytes."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow([sanitize_csv_cell(col) for col in columns])
    for row in rows:
        writer.writerow([sanitize_csv_cell(row.get(col)) for col in columns])
    return buf.getvalue().encode("utf-8")
