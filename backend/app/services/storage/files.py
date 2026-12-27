"""Safe local file storage service with path traversal prevention."""

from __future__ import annotations

import re
import shutil
from pathlib import Path
from uuid import uuid4

from app.core.config import get_settings
from app.core.errors import RowhouseError

_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")
_ALLOWED_ID_RE = re.compile(r"^[a-f0-9-]{36}$")


def sanitize_filename(filename: str, fallback: str = "dataset") -> str:
    """Produce a safe download filename stripped of path components."""
    base = Path(filename).name.strip()
    cleaned = _SAFE_NAME_RE.sub("_", base).strip("._")
    return cleaned[:120] or fallback


def validate_safe_id(value: str, label: str = "identifier") -> str:
    if not _ALLOWED_ID_RE.match(value):
        raise RowhouseError(
            "INVALID_ID",
            f"Invalid {label} format.",
            status_code=400,
        )
    return value


def ensure_within_storage(path: Path) -> Path:
    """Verify a resolved path remains inside the configured storage directory."""
    storage_root = get_settings().resolved_storage_dir.resolve()
    resolved = path.resolve()
    try:
        resolved.relative_to(storage_root)
    except ValueError as exc:
        raise RowhouseError(
            "INVALID_STORAGE_PATH",
            "Access to the requested file path is not allowed.",
            status_code=400,
        ) from exc
    return resolved


def storage_relative_path(path: Path) -> str:
    """Return a POSIX path relative to storage_dir for database persistence."""
    storage_root = get_settings().resolved_storage_dir.resolve()
    resolved = ensure_within_storage(path)
    return resolved.relative_to(storage_root).as_posix()


def resolve_storage_path(rel_path: str) -> Path:
    """Resolve a stored relative path safely inside storage_dir."""
    storage_root = get_settings().resolved_storage_dir.resolve()
    candidate = (storage_root / rel_path).resolve()
    return ensure_within_storage(candidate)


def save_temp_upload(content: bytes, suffix: str) -> tuple[str, Path]:
    """Persist an uploaded file to temporary storage under a generated UUID name."""
    settings = get_settings()
    settings.ensure_storage_dirs()
    file_id = str(uuid4())
    ext = suffix.lower() if suffix.startswith(".") else f".{suffix.lower()}"
    target = settings.resolved_storage_dir / "temporary" / f"{file_id}{ext}"
    target.write_bytes(content)
    return file_id, target


def find_temp_upload(temp_file_id: str) -> Path:
    """Locate a previously uploaded temporary file by UUID."""
    validate_safe_id(temp_file_id, "temporary file ID")
    temp_dir = get_settings().resolved_storage_dir / "temporary"
    for ext in (".csv", ".xlsx"):
        candidate = temp_dir / f"{temp_file_id}{ext}"
        if candidate.is_file():
            return ensure_within_storage(candidate)
    raise RowhouseError(
        "TEMP_FILE_NOT_FOUND",
        "The uploaded preview file has expired or was not found. Please upload the file again.",
        status_code=404,
    )


def promote_to_original(source_path: Path, dataset_id: str, ext: str) -> str:
    """Copy an uploaded or sample file into immutable originals storage."""
    settings = get_settings()
    settings.ensure_storage_dirs()
    safe_ext = ext.lower() if ext.startswith(".") else f".{ext.lower()}"
    target = settings.resolved_storage_dir / "originals" / f"{dataset_id}{safe_ext}"
    shutil.copy2(source_path, target)
    return storage_relative_path(target)


def create_version_path(dataset_id: str, version_number: int) -> Path:
    """Allocate a canonical path for a dataset version CSV snapshot."""
    settings = get_settings()
    settings.ensure_storage_dirs()
    dataset_dir = settings.resolved_storage_dir / "versions" / dataset_id
    dataset_dir.mkdir(parents=True, exist_ok=True)
    return ensure_within_storage(dataset_dir / f"v{version_number}.csv")


def delete_dataset_files(dataset_id: str, original_rel_path: str | None) -> None:
    """Safely remove stored original and version files for a deleted dataset."""
    settings = get_settings()
    if original_rel_path:
        try:
            original = resolve_storage_path(original_rel_path)
            if original.is_file():
                original.unlink()
        except RowhouseError:
            pass
    versions_dir = settings.resolved_storage_dir / "versions" / dataset_id
    try:
        resolved = ensure_within_storage(versions_dir)
        if resolved.is_dir():
            shutil.rmtree(resolved)
    except RowhouseError:
        pass
