"""Project management and one-click sample project endpoints."""

from __future__ import annotations

from uuid import uuid4

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import asc, desc, func
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import RowhouseError
from app.db.session import get_db
from app.models.entities import Dataset, DatasetVersion, Project
from app.schemas.resources import ProjectCreate, ProjectResponse, ProjectUpdate
from app.services.datasets.helpers import get_project_or_404, serialize_dataset
from app.services.ingestion.parser import (
    infer_schema,
    parse_file_to_dataframe,
    save_version_dataframe,
)
from app.services.storage.files import (
    create_version_path,
    delete_dataset_files,
    promote_to_original,
    storage_relative_path,
)

router = APIRouter()


def _project_response(db: Session, project: Project) -> ProjectResponse:
    count = db.query(func.count(Dataset.id)).filter(Dataset.project_id == project.id).scalar() or 0
    return ProjectResponse(
        id=project.id,
        name=project.name,
        description=project.description,
        dataset_count=int(count),
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


@router.get("/projects", response_model=list[ProjectResponse])
def list_projects(
    search: str = Query(default="", max_length=200),
    sort: str = Query(default="updated_at", pattern="^(name|created_at|updated_at)$"),
    order: str = Query(default="desc", pattern="^(asc|desc)$"),
    db: Session = Depends(get_db),
) -> list[ProjectResponse]:
    query = db.query(Project)
    if search.strip():
        needle = f"%{search.strip()}%"
        query = query.filter((Project.name.ilike(needle)) | (Project.description.ilike(needle)))
    sort_col = {
        "name": Project.name,
        "created_at": Project.created_at,
        "updated_at": Project.updated_at,
    }[sort]
    query = query.order_by(asc(sort_col) if order == "asc" else desc(sort_col))
    projects = query.all()
    return [_project_response(db, p) for p in projects]


@router.post("/projects", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(payload: ProjectCreate, db: Session = Depends(get_db)) -> ProjectResponse:
    project = Project(name=payload.name.strip(), description=payload.description.strip())
    db.add(project)
    db.commit()
    db.refresh(project)
    return _project_response(db, project)


@router.post("/projects/sample", status_code=status.HTTP_201_CREATED)
def create_sample_project(db: Session = Depends(get_db)) -> dict[str, object]:
    """Create a new project preloaded with the bundled synthetic retail sales dataset."""
    settings = get_settings()
    sample_path = settings.samples_dir / "retail_sales.csv"
    if not sample_path.is_file():
        raise RowhouseError(
            "SAMPLE_NOT_FOUND",
            "Bundled sample dataset (samples/retail_sales.csv) could not be found.",
            status_code=404,
        )

    df, _ = parse_file_to_dataframe(sample_path)
    schema = infer_schema(df)

    project = Project(
        name="Retail Sales Sample",
        description="Synthetic retail sales dataset (seed 42) across regions, categories, segments, and 18 months of orders.",
    )
    db.add(project)
    db.flush()

    dataset_id = str(uuid4())
    original_rel = promote_to_original(sample_path, dataset_id, ".csv")
    version_path = create_version_path(dataset_id, 1)
    save_version_dataframe(df, version_path)

    dataset = Dataset(
        id=dataset_id,
        project_id=project.id,
        name="Retail Sales (Synthetic)",
        original_filename="retail_sales.csv",
        file_type="csv",
        selected_sheet=None,
        original_path=original_rel,
        is_sample=True,
        row_count=len(df),
        column_count=len(df.columns),
        columns_schema=schema,
    )
    db.add(dataset)
    db.flush()

    version = DatasetVersion(
        dataset_id=dataset.id,
        parent_version_id=None,
        version_number=1,
        operation_type="import",
        operation_label="Original sample import",
        operation_parameters={"source": "samples/retail_sales.csv", "synthetic": True},
        storage_path=storage_relative_path(version_path),
        row_count=len(df),
        column_count=len(df.columns),
        columns_schema=schema,
    )
    db.add(version)
    db.flush()

    dataset.active_version_id = version.id
    db.commit()
    db.refresh(project)
    db.refresh(dataset)

    return {
        "project": _project_response(db, project).model_dump(),
        "dataset": serialize_dataset(db, dataset),
    }


@router.get("/projects/{project_id}", response_model=ProjectResponse)
def get_project(project_id: str, db: Session = Depends(get_db)) -> ProjectResponse:
    project = get_project_or_404(db, project_id)
    return _project_response(db, project)


@router.patch("/projects/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: str,
    payload: ProjectUpdate,
    db: Session = Depends(get_db),
) -> ProjectResponse:
    project = get_project_or_404(db, project_id)
    if payload.name is not None:
        trimmed = payload.name.strip()
        if not trimmed:
            raise RowhouseError("INVALID_NAME", "Project name cannot be empty.")
        project.name = trimmed
    if payload.description is not None:
        project.description = payload.description.strip()
    db.commit()
    db.refresh(project)
    return _project_response(db, project)


@router.delete("/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: str, db: Session = Depends(get_db)) -> None:
    project = get_project_or_404(db, project_id)
    datasets_to_clean = [(d.id, d.original_path) for d in project.datasets]
    db.delete(project)
    db.commit()
    for dataset_id, orig_path in datasets_to_clean:
        delete_dataset_files(dataset_id, orig_path)
