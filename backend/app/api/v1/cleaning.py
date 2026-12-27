"""Data cleaning preview/apply and dataset version history endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.errors import RowhouseError
from app.db.base import utc_now
from app.db.session import get_db
from app.models.entities import CleaningOperation, DatasetVersion
from app.schemas.resources import CleaningRequest
from app.services.cleaning.engine import OPERATION_LABELS, execute_cleaning
from app.services.datasets.helpers import (
    get_active_version,
    get_dataset_or_404,
    invalidate_dataset_caches,
    load_active_dataframe,
    serialize_dataset,
    serialize_version,
)
from app.services.ingestion.parser import infer_schema, save_version_dataframe
from app.services.storage.files import create_version_path, storage_relative_path

router = APIRouter()


@router.get("/cleaning/operations")
def list_cleaning_operations() -> list[dict[str, str]]:
    return [{"id": k, "label": v} for k, v in OPERATION_LABELS.items()]


@router.post("/datasets/{dataset_id}/clean/preview")
def preview_cleaning(
    dataset_id: str,
    payload: CleaningRequest,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Run a non-mutating cleaning preview against the active dataset version."""
    dataset = get_dataset_or_404(db, dataset_id)
    df, version = load_active_dataframe(db, dataset)
    _, meta = execute_cleaning(df, payload)
    meta["source_version_id"] = version.id
    meta["source_version_number"] = version.version_number
    return meta


@router.post("/datasets/{dataset_id}/clean/apply")
def apply_cleaning(
    dataset_id: str,
    payload: CleaningRequest,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Apply a cleaning operation by creating a new immutable version snapshot."""
    dataset = get_dataset_or_404(db, dataset_id)
    df, source_version = load_active_dataframe(db, dataset)
    cleaned_df, meta = execute_cleaning(df, payload)
    new_schema = infer_schema(cleaned_df)

    max_num = (
        db.query(func.max(DatasetVersion.version_number))
        .filter(DatasetVersion.dataset_id == dataset.id)
        .scalar()
        or 0
    )
    next_num = int(max_num) + 1
    version_path = create_version_path(dataset.id, next_num)
    save_version_dataframe(cleaned_df, version_path)

    new_version = DatasetVersion(
        dataset_id=dataset.id,
        parent_version_id=source_version.id,
        version_number=next_num,
        operation_type=payload.operation,
        operation_label=meta["operation_label"],
        operation_parameters={
            "columns": payload.columns,
            "parameters": payload.parameters,
            "filters": [f.model_dump() for f in payload.filters],
        },
        storage_path=storage_relative_path(version_path),
        row_count=len(cleaned_df),
        column_count=len(cleaned_df.columns),
        columns_schema=new_schema,
    )
    db.add(new_version)
    db.flush()

    cleaning_op = CleaningOperation(
        dataset_id=dataset.id,
        source_version_id=source_version.id,
        resulting_version_id=new_version.id,
        operation_type=payload.operation,
        parameters=new_version.operation_parameters,
        affected_rows=meta["affected_rows"],
        summary=meta["summary"],
    )
    db.add(cleaning_op)

    dataset.active_version_id = new_version.id
    dataset.row_count = len(cleaned_df)
    dataset.column_count = len(cleaned_df.columns)
    dataset.columns_schema = new_schema
    dataset.updated_at = utc_now()
    invalidate_dataset_caches(db, dataset.id)
    db.commit()
    db.refresh(dataset)
    db.refresh(new_version)

    return {
        "dataset": serialize_dataset(db, dataset),
        "version": serialize_version(new_version, dataset.active_version_id),
        "summary": meta,
    }


@router.get("/datasets/{dataset_id}/clean/history")
def get_cleaning_history(dataset_id: str, db: Session = Depends(get_db)) -> list[dict[str, object]]:
    get_dataset_or_404(db, dataset_id)
    ops = (
        db.query(CleaningOperation)
        .filter(CleaningOperation.dataset_id == dataset_id)
        .order_by(CleaningOperation.created_at.desc())
        .all()
    )
    return [
        {
            "id": op.id,
            "dataset_id": op.dataset_id,
            "source_version_id": op.source_version_id,
            "resulting_version_id": op.resulting_version_id,
            "operation_type": op.operation_type,
            "operation_label": OPERATION_LABELS.get(op.operation_type, op.operation_type),
            "parameters": op.parameters,
            "affected_rows": op.affected_rows,
            "summary": op.summary,
            "created_at": op.created_at,
        }
        for op in ops
    ]


@router.get("/datasets/{dataset_id}/versions")
def list_versions(dataset_id: str, db: Session = Depends(get_db)) -> list[dict[str, object]]:
    dataset = get_dataset_or_404(db, dataset_id)
    versions = (
        db.query(DatasetVersion)
        .filter(DatasetVersion.dataset_id == dataset.id)
        .order_by(DatasetVersion.version_number.desc())
        .all()
    )
    return [serialize_version(v, dataset.active_version_id) for v in versions]


def _activate_version(db: Session, dataset_id: str, version: DatasetVersion) -> dict[str, object]:
    dataset = get_dataset_or_404(db, dataset_id)
    dataset.active_version_id = version.id
    dataset.row_count = version.row_count
    dataset.column_count = version.column_count
    dataset.columns_schema = version.columns_schema or []
    dataset.updated_at = utc_now()
    invalidate_dataset_caches(db, dataset.id)
    db.commit()
    db.refresh(dataset)
    return {
        "dataset": serialize_dataset(db, dataset),
        "version": serialize_version(version, dataset.active_version_id),
    }


@router.post("/datasets/{dataset_id}/versions/{version_id}/restore")
def restore_version(
    dataset_id: str,
    version_id: str,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    dataset = get_dataset_or_404(db, dataset_id)
    version = db.get(DatasetVersion, version_id)
    if not version or version.dataset_id != dataset.id:
        raise RowhouseError("VERSION_NOT_FOUND", "Dataset version not found.", status_code=404)
    return _activate_version(db, dataset.id, version)


@router.post("/datasets/{dataset_id}/undo")
def undo_last_operation(dataset_id: str, db: Session = Depends(get_db)) -> dict[str, object]:
    dataset = get_dataset_or_404(db, dataset_id)
    active = get_active_version(db, dataset)
    if not active.parent_version_id:
        raise RowhouseError(
            "CANNOT_UNDO",
            "You are already on the original imported version of this dataset.",
            status_code=400,
        )
    parent = db.get(DatasetVersion, active.parent_version_id)
    if not parent or parent.dataset_id != dataset.id:
        raise RowhouseError("VERSION_NOT_FOUND", "Previous version could not be located.", status_code=404)
    return _activate_version(db, dataset.id, parent)


@router.post("/datasets/{dataset_id}/reset")
def reset_to_original(dataset_id: str, db: Session = Depends(get_db)) -> dict[str, object]:
    dataset = get_dataset_or_404(db, dataset_id)
    original = (
        db.query(DatasetVersion)
        .filter(DatasetVersion.dataset_id == dataset.id)
        .order_by(DatasetVersion.version_number.asc())
        .first()
    )
    if not original:
        raise RowhouseError("VERSION_NOT_FOUND", "Original version not found.", status_code=404)
    return _activate_version(db, dataset.id, original)
