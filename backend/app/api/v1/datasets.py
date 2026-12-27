"""Dataset upload, Excel sheet selection, preview, import, sample download, and management."""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import RowhouseError
from app.db.base import utc_now
from app.db.session import get_db
from app.models.entities import Dataset, DatasetVersion
from app.schemas.resources import DatasetImportRequest, DatasetUpdate
from app.services.datasets.helpers import (
    get_dataset_or_404,
    get_project_or_404,
    serialize_dataset,
)
from app.services.ingestion.parser import (
    SUPPORTED_EXTENSIONS,
    infer_schema,
    list_excel_sheets,
    parse_file_to_dataframe,
    save_version_dataframe,
    to_json_value,
)
from app.services.storage.files import (
    create_version_path,
    delete_dataset_files,
    find_temp_upload,
    promote_to_original,
    save_temp_upload,
    storage_relative_path,
)

router = APIRouter()


@router.get("/samples/retail_sales")
def download_sample_csv() -> FileResponse:
    sample_path = get_settings().samples_dir / "retail_sales.csv"
    if not sample_path.is_file():
        raise RowhouseError("SAMPLE_NOT_FOUND", "Sample dataset not found.", status_code=404)
    return FileResponse(
        path=str(sample_path),
        filename="retail_sales.csv",
        media_type="text/csv",
    )


@router.get("/samples/retail_sales/preview")
def preview_sample_csv() -> dict[str, object]:
    sample_path = get_settings().samples_dir / "retail_sales.csv"
    if not sample_path.is_file():
        raise RowhouseError("SAMPLE_NOT_FOUND", "Sample dataset not found.", status_code=404)
    df, _ = parse_file_to_dataframe(sample_path)
    schema = infer_schema(df)
    preview_rows = [
        {c: to_json_value(v) for c, v in zip(df.columns, row, strict=False)}
        for row in df.head(10).itertuples(index=False, name=None)
    ]
    return {
        "name": "Retail Sales (Synthetic)",
        "filename": "retail_sales.csv",
        "synthetic": True,
        "row_count": len(df),
        "column_count": len(df.columns),
        "columns_schema": schema,
        "preview_rows": preview_rows,
    }


@router.get("/projects/{project_id}/datasets")
def list_project_datasets(project_id: str, db: Session = Depends(get_db)) -> list[dict[str, object]]:
    get_project_or_404(db, project_id)
    datasets = (
        db.query(Dataset)
        .filter(Dataset.project_id == project_id)
        .order_by(Dataset.updated_at.desc())
        .all()
    )
    return [serialize_dataset(db, d) for d in datasets]


async def _read_validated_upload(file: UploadFile) -> tuple[str, bytes, str]:
    settings = get_settings()
    filename = Path(file.filename or "upload").name
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise RowhouseError(
            "UNSUPPORTED_FILE_TYPE",
            f"Unsupported file type '{ext or 'unknown'}'. Upload a .csv or .xlsx file.",
            status_code=400,
        )
    content = await file.read()
    if not content:
        raise RowhouseError("EMPTY_FILE", "The uploaded file is empty.", status_code=400)
    if len(content) > settings.max_upload_bytes:
        raise RowhouseError(
            "FILE_TOO_LARGE",
            f"File exceeds the maximum upload size of {settings.max_upload_mb} MB.",
            status_code=413,
        )
    return filename, content, ext


@router.post("/datasets/preview")
async def preview_uploaded_dataset(
    file: UploadFile = File(...),
    selected_sheet: str | None = Form(default=None),
) -> dict[str, object]:
    """Validate and preview a CSV or XLSX file prior to import."""
    filename, content, ext = await _read_validated_upload(file)
    temp_id, temp_path = save_temp_upload(content, ext)

    sheets: list[str] = []
    sheet_used: str | None = None
    if ext == ".xlsx":
        try:
            sheets = list_excel_sheets(temp_path)
            sheet_used = selected_sheet if selected_sheet and selected_sheet in sheets else sheets[0]
        except RowhouseError:
            temp_path.unlink(missing_ok=True)
            raise

    try:
        df, sheet_used = parse_file_to_dataframe(temp_path, selected_sheet=sheet_used)
    except RowhouseError:
        # Keep temp file for XLSX if user simply picked an empty sheet so they can switch sheets
        if ext != ".xlsx":
            temp_path.unlink(missing_ok=True)
            raise
        return {
            "temp_file_id": temp_id,
            "original_filename": filename,
            "file_type": ext.lstrip("."),
            "sheets": sheets,
            "selected_sheet": sheet_used,
            "empty_sheet": True,
            "error_message": f"Sheet '{sheet_used}' is empty or contains no usable data rows. Choose another sheet.",
            "row_count": 0,
            "column_count": 0,
            "columns_schema": [],
            "preview_rows": [],
        }

    schema = infer_schema(df)
    preview_rows = [
        {c: to_json_value(v) for c, v in zip(df.columns, row, strict=False)}
        for row in df.head(15).itertuples(index=False, name=None)
    ]
    return {
        "temp_file_id": temp_id,
        "original_filename": filename,
        "file_type": ext.lstrip("."),
        "sheets": sheets,
        "selected_sheet": sheet_used,
        "empty_sheet": False,
        "row_count": len(df),
        "column_count": len(df.columns),
        "columns_schema": schema,
        "preview_rows": preview_rows,
    }


@router.post("/datasets/excel/sheets")
async def preview_excel_sheets(file: UploadFile = File(...)) -> dict[str, object]:
    """Upload an XLSX temporarily and return its available sheet names."""
    filename, content, ext = await _read_validated_upload(file)
    if ext != ".xlsx":
        raise RowhouseError("UNSUPPORTED_FILE_TYPE", "Sheet listing is only supported for .xlsx files.")
    temp_id, temp_path = save_temp_upload(content, ext)
    try:
        sheets = list_excel_sheets(temp_path)
    except RowhouseError:
        temp_path.unlink(missing_ok=True)
        raise
    return {"temp_file_id": temp_id, "original_filename": filename, "sheets": sheets}


@router.post("/datasets/excel/preview-sheet")
def preview_existing_excel_sheet(
    temp_file_id: str,
    selected_sheet: str,
) -> dict[str, object]:
    """Re-preview a different sheet of an already uploaded temporary Excel file."""
    temp_path = find_temp_upload(temp_file_id)
    if temp_path.suffix.lower() != ".xlsx":
        raise RowhouseError("INVALID_FILE_TYPE", "Selected temporary file is not an Excel workbook.")
    sheets = list_excel_sheets(temp_path)
    if selected_sheet not in sheets:
        raise RowhouseError("INVALID_SHEET", f"Sheet '{selected_sheet}' does not exist.", details={"available_sheets": sheets})
    try:
        df, sheet_used = parse_file_to_dataframe(temp_path, selected_sheet=selected_sheet)
    except RowhouseError as exc:
        return {
            "temp_file_id": temp_file_id,
            "file_type": "xlsx",
            "sheets": sheets,
            "selected_sheet": selected_sheet,
            "empty_sheet": True,
            "error_message": exc.message,
            "row_count": 0,
            "column_count": 0,
            "columns_schema": [],
            "preview_rows": [],
        }

    schema = infer_schema(df)
    preview_rows = [
        {c: to_json_value(v) for c, v in zip(df.columns, row, strict=False)}
        for row in df.head(15).itertuples(index=False, name=None)
    ]
    return {
        "temp_file_id": temp_file_id,
        "file_type": "xlsx",
        "sheets": sheets,
        "selected_sheet": sheet_used,
        "empty_sheet": False,
        "row_count": len(df),
        "column_count": len(df.columns),
        "columns_schema": schema,
        "preview_rows": preview_rows,
    }


@router.post("/datasets/import", status_code=status.HTTP_201_CREATED)
def import_dataset(payload: DatasetImportRequest, db: Session = Depends(get_db)) -> dict[str, object]:
    """Commit a previewed temporary upload into a project with an immutable original and v1 snapshot."""
    project = get_project_or_404(db, payload.project_id)
    temp_path = find_temp_upload(payload.temp_file_id)
    ext = temp_path.suffix.lower()

    df, sheet_used = parse_file_to_dataframe(temp_path, selected_sheet=payload.selected_sheet)
    schema = infer_schema(df)

    dataset_id = str(uuid4())
    original_rel = promote_to_original(temp_path, dataset_id, ext)
    version_path = create_version_path(dataset_id, 1)
    save_version_dataframe(df, version_path)

    dataset = Dataset(
        id=dataset_id,
        project_id=project.id,
        name=payload.name.strip(),
        original_filename=f"{payload.name.strip()}{ext}",
        file_type=ext.lstrip("."),
        selected_sheet=sheet_used,
        original_path=original_rel,
        is_sample=False,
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
        operation_label="Original import",
        operation_parameters={"selected_sheet": sheet_used} if sheet_used else {},
        storage_path=storage_relative_path(version_path),
        row_count=len(df),
        column_count=len(df.columns),
        columns_schema=schema,
    )
    db.add(version)
    db.flush()

    dataset.active_version_id = version.id
    project.updated_at = utc_now()
    db.commit()
    db.refresh(dataset)

    temp_path.unlink(missing_ok=True)
    return serialize_dataset(db, dataset)


@router.post("/projects/{project_id}/datasets/upload", status_code=status.HTTP_201_CREATED)
async def direct_upload_dataset(
    project_id: str,
    file: UploadFile = File(...),
    name: str | None = Form(default=None),
    selected_sheet: str | None = Form(default=None),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Convenience single-step upload and import endpoint."""
    project = get_project_or_404(db, project_id)
    filename, content, ext = await _read_validated_upload(file)
    _, temp_path = save_temp_upload(content, ext)
    try:
        df, sheet_used = parse_file_to_dataframe(temp_path, selected_sheet=selected_sheet)
        schema = infer_schema(df)
        dataset_id = str(uuid4())
        original_rel = promote_to_original(temp_path, dataset_id, ext)
        version_path = create_version_path(dataset_id, 1)
        save_version_dataframe(df, version_path)
    finally:
        temp_path.unlink(missing_ok=True)

    display_name = (name or Path(filename).stem).strip() or "Untitled Dataset"
    dataset = Dataset(
        id=dataset_id,
        project_id=project.id,
        name=display_name,
        original_filename=filename,
        file_type=ext.lstrip("."),
        selected_sheet=sheet_used,
        original_path=original_rel,
        is_sample=False,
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
        operation_label="Original import",
        operation_parameters={"selected_sheet": sheet_used} if sheet_used else {},
        storage_path=storage_relative_path(version_path),
        row_count=len(df),
        column_count=len(df.columns),
        columns_schema=schema,
    )
    db.add(version)
    db.flush()
    dataset.active_version_id = version.id
    project.updated_at = utc_now()
    db.commit()
    db.refresh(dataset)
    return serialize_dataset(db, dataset)


@router.get("/datasets/{dataset_id}")
def get_dataset(dataset_id: str, db: Session = Depends(get_db)) -> dict[str, object]:
    dataset = get_dataset_or_404(db, dataset_id)
    return serialize_dataset(db, dataset)


@router.patch("/datasets/{dataset_id}")
def update_dataset(
    dataset_id: str,
    payload: DatasetUpdate,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    dataset = get_dataset_or_404(db, dataset_id)
    trimmed = payload.name.strip()
    if not trimmed:
        raise RowhouseError("INVALID_NAME", "Dataset name cannot be empty.")
    dataset.name = trimmed
    db.commit()
    db.refresh(dataset)
    return serialize_dataset(db, dataset)


@router.delete("/datasets/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_dataset(dataset_id: str, db: Session = Depends(get_db)) -> None:
    dataset = get_dataset_or_404(db, dataset_id)
    orig = dataset.original_path
    ds_id = dataset.id
    db.delete(dataset)
    db.commit()
    delete_dataset_files(ds_id, orig)
