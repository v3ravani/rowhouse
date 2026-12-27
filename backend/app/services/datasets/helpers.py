"""Shared database lookup, cache invalidation, and serialization helpers."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy.orm import Session

from app.core.errors import RowhouseError
from app.models.entities import (
    CachedInsights,
    CachedProfile,
    Dataset,
    DatasetVersion,
    Project,
)
from app.services.ingestion.parser import load_version_dataframe
from app.services.storage.files import resolve_storage_path


def get_project_or_404(db: Session, project_id: str) -> Project:
    project = db.get(Project, project_id)
    if not project:
        raise RowhouseError("PROJECT_NOT_FOUND", "Project not found.", status_code=404)
    return project


def get_dataset_or_404(db: Session, dataset_id: str) -> Dataset:
    dataset = db.get(Dataset, dataset_id)
    if not dataset:
        raise RowhouseError("DATASET_NOT_FOUND", "Dataset not found.", status_code=404)
    return dataset


def get_active_version(db: Session, dataset: Dataset) -> DatasetVersion:
    if dataset.active_version_id:
        version = db.get(DatasetVersion, dataset.active_version_id)
        if version and version.dataset_id == dataset.id:
            return version
    version = (
        db.query(DatasetVersion)
        .filter(DatasetVersion.dataset_id == dataset.id)
        .order_by(DatasetVersion.version_number.desc())
        .first()
    )
    if not version:
        raise RowhouseError(
            "VERSION_NOT_FOUND",
            "No dataset version is available for this dataset.",
            status_code=404,
        )
    return version


def load_active_dataframe(db: Session, dataset: Dataset) -> tuple[pd.DataFrame, DatasetVersion]:
    version = get_active_version(db, dataset)
    path: Path = resolve_storage_path(version.storage_path)
    df = load_version_dataframe(path)
    return df, version


def invalidate_dataset_caches(db: Session, dataset_id: str) -> None:
    db.query(CachedProfile).filter(CachedProfile.dataset_id == dataset_id).delete()
    db.query(CachedInsights).filter(CachedInsights.dataset_id == dataset_id).delete()


def serialize_dataset(db: Session, dataset: Dataset) -> dict[str, Any]:
    active_version_number = 1
    if dataset.active_version_id:
        v = db.get(DatasetVersion, dataset.active_version_id)
        if v:
            active_version_number = v.version_number
    return {
        "id": dataset.id,
        "project_id": dataset.project_id,
        "name": dataset.name,
        "original_filename": dataset.original_filename,
        "file_type": dataset.file_type,
        "selected_sheet": dataset.selected_sheet,
        "active_version_id": dataset.active_version_id,
        "active_version_number": active_version_number,
        "is_sample": dataset.is_sample,
        "row_count": dataset.row_count,
        "column_count": dataset.column_count,
        "columns_schema": dataset.columns_schema or [],
        "created_at": dataset.created_at,
        "updated_at": dataset.updated_at,
    }


def serialize_version(version: DatasetVersion, active_version_id: str | None) -> dict[str, Any]:
    return {
        "id": version.id,
        "dataset_id": version.dataset_id,
        "parent_version_id": version.parent_version_id,
        "version_number": version.version_number,
        "operation_type": version.operation_type,
        "operation_label": version.operation_label,
        "operation_parameters": version.operation_parameters or {},
        "row_count": version.row_count,
        "column_count": version.column_count,
        "is_active": version.id == active_version_id,
        "created_at": version.created_at,
    }
