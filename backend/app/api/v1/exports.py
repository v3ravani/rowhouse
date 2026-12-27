"""Safe dataset, version, filtered view, profile, and chart data export endpoints."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.errors import RowhouseError
from app.db.session import get_db
from app.models.entities import DatasetVersion, SavedChart
from app.schemas.analytics import ChartSpecification, SortSpec
from app.schemas.resources import ExportRequest
from app.services.analytics.engine import (
    apply_filters,
    apply_search,
    apply_sort,
    compute_chart_data,
    require_columns,
)
from app.services.datasets.helpers import get_dataset_or_404, load_active_dataframe
from app.services.exports.csv_export import dataframe_to_safe_csv, records_to_safe_csv
from app.services.ingestion.parser import load_version_dataframe
from app.services.profiling.profiler import compute_dataset_profile
from app.services.storage.files import resolve_storage_path, sanitize_filename

router = APIRouter()


@router.post("/datasets/{dataset_id}/export")
def export_dataset(
    dataset_id: str,
    payload: ExportRequest,
    db: Session = Depends(get_db),
) -> Response:
    dataset = get_dataset_or_404(db, dataset_id)
    safe_base = sanitize_filename(dataset.name, "dataset")

    if payload.scope == "original":
        original = (
            db.query(DatasetVersion)
            .filter(DatasetVersion.dataset_id == dataset.id)
            .order_by(DatasetVersion.version_number.asc())
            .first()
        )
        if not original:
            raise RowhouseError("VERSION_NOT_FOUND", "Original version not found.", status_code=404)
        df = load_version_dataframe(resolve_storage_path(original.storage_path))
        csv_bytes = dataframe_to_safe_csv(df)
        filename = f"{safe_base}_original.csv"
        return Response(
            content=csv_bytes,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    if payload.scope == "version":
        if not payload.version_id:
            raise RowhouseError("INVALID_PARAMETER", "version_id is required when exporting a specific version.")
        ver = db.get(DatasetVersion, payload.version_id)
        if not ver or ver.dataset_id != dataset.id:
            raise RowhouseError("VERSION_NOT_FOUND", "Selected dataset version not found.", status_code=404)
        df = load_version_dataframe(resolve_storage_path(ver.storage_path))
        csv_bytes = dataframe_to_safe_csv(df)
        filename = f"{safe_base}_v{ver.version_number}.csv"
        return Response(
            content=csv_bytes,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    df, version = load_active_dataframe(db, dataset)

    if payload.scope == "profile":
        profile = compute_dataset_profile(df, schema=version.columns_schema)
        body = json.dumps(profile, indent=2).encode("utf-8")
        filename = f"{safe_base}_v{version.version_number}_profile.json"
        return Response(
            content=body,
            media_type="application/json; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    if payload.scope == "filtered":
        df = apply_filters(df, payload.filters)
        df = apply_search(df, payload.search)
        if payload.sort:
            sort_specs = [SortSpec.model_validate(s) for s in payload.sort]
            df = apply_sort(df, sort_specs)
        if payload.columns:
            require_columns(df, payload.columns)
            df = df[payload.columns]
        filename = f"{safe_base}_v{version.version_number}_filtered.csv"
    else:
        filename = f"{safe_base}_v{version.version_number}.csv"

    csv_bytes = dataframe_to_safe_csv(df)
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/charts/{chart_id}/export/data")
def export_chart_data(chart_id: str, db: Session = Depends(get_db)) -> Response:
    chart = db.get(SavedChart, chart_id)
    if not chart:
        raise RowhouseError("CHART_NOT_FOUND", "Saved chart not found.", status_code=404)
    dataset = get_dataset_or_404(db, chart.dataset_id)
    df, version = load_active_dataframe(db, dataset)
    spec = ChartSpecification.model_validate(chart.chart_specification)
    computed = compute_chart_data(df, spec, schema=version.columns_schema)
    rows = computed["data"]
    columns = list(rows[0].keys()) if rows else [computed["x_key"], computed["y_key"]]
    csv_bytes = records_to_safe_csv(columns, rows)
    filename = f"{sanitize_filename(chart.title, 'chart')}_data.csv"
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
