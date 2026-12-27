"""Schemas for projects, datasets, charts, cleaning, versions, AI, and exports."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.analytics import ChartSpecification, FilterCondition


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    description: str = Field(default="", max_length=1000)


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=1000)


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    description: str
    dataset_count: int = 0
    created_at: datetime
    updated_at: datetime


class ColumnSchema(BaseModel):
    name: str
    dtype: Literal["integer", "float", "boolean", "date", "datetime", "categorical", "text", "unknown"]
    nullable: bool = True
    non_null_count: int = 0
    missing_count: int = 0
    unique_count: int = 0
    sample_values: list[Any] = Field(default_factory=list)


class DatasetVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    dataset_id: str
    parent_version_id: str | None = None
    version_number: int
    operation_type: str
    operation_label: str
    operation_parameters: dict[str, Any]
    row_count: int
    column_count: int
    is_active: bool = False
    created_at: datetime


class DatasetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    name: str
    original_filename: str
    file_type: str
    selected_sheet: str | None = None
    active_version_id: str | None = None
    active_version_number: int = 1
    is_sample: bool = False
    row_count: int
    column_count: int
    columns_schema: list[ColumnSchema]
    created_at: datetime
    updated_at: datetime


class DatasetUpdate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)


class DatasetImportRequest(BaseModel):
    project_id: str
    temp_file_id: str
    name: str = Field(..., min_length=1, max_length=200)
    selected_sheet: str | None = None


class SavedChartCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    chart_specification: ChartSpecification
    show_on_dashboard: bool = True


class SavedChartUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    chart_specification: ChartSpecification | None = None
    dashboard_position: int | None = None
    show_on_dashboard: bool | None = None


class SavedChartResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    dataset_id: str
    dataset_version_id: str | None = None
    title: str
    chart_specification: dict[str, Any]
    dashboard_position: int
    show_on_dashboard: bool
    created_at: datetime
    updated_at: datetime


class DashboardUpdateRequest(BaseModel):
    chart_order: list[str] = Field(default_factory=list)
    hidden_auto_charts: list[str] = Field(default_factory=list)
    default_filters: list[FilterCondition] = Field(default_factory=list)


CleaningOperationType = Literal[
    "remove_duplicates",
    "drop_missing_rows",
    "drop_high_missing_columns",
    "fill_mean",
    "fill_median",
    "fill_mode",
    "fill_custom",
    "rename_column",
    "drop_columns",
    "trim_whitespace",
    "text_lower",
    "text_upper",
    "text_title",
    "convert_type",
    "parse_dates",
    "remove_outliers",
    "remove_filtered_rows",
]


class CleaningRequest(BaseModel):
    operation: CleaningOperationType
    columns: list[str] = Field(default_factory=list)
    parameters: dict[str, Any] = Field(default_factory=dict)
    filters: list[FilterCondition] = Field(default_factory=list)


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000)
    conversation_id: str | None = None
    exclude_sensitive_columns: bool = True


class AiChartRequest(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=600)
    filters: list[FilterCondition] = Field(default_factory=list)


class ExportRequest(BaseModel):
    scope: Literal["current", "original", "filtered", "version", "profile"] = "current"
    version_id: str | None = None
    filters: list[FilterCondition] = Field(default_factory=list)
    search: str = ""
    sort: list[dict[str, str]] = Field(default_factory=list)
    columns: list[str] | None = None
