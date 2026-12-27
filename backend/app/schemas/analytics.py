"""Shared filter, sort, pagination, and analytics query schemas."""

from typing import Any, Literal

from pydantic import BaseModel, Field

FilterOperator = Literal[
    "equals",
    "not_equals",
    "contains",
    "not_contains",
    "is_empty",
    "is_not_empty",
    "gt",
    "lt",
    "gte",
    "lte",
    "between",
    "before",
    "after",
    "on",
    "is_true",
    "is_false",
]

AggregationType = Literal[
    "count",
    "sum",
    "avg",
    "min",
    "max",
    "median",
    "distinct_count",
]

DateGranularity = Literal["day", "week", "month", "quarter", "year"]

ChartType = Literal[
    "bar",
    "horizontal_bar",
    "line",
    "area",
    "donut",
    "scatter",
    "histogram",
]

SortDirection = Literal["asc", "desc"]


class FilterCondition(BaseModel):
    column: str = Field(..., min_length=1, max_length=200)
    operator: FilterOperator
    value: Any = None
    value_end: Any = None


class SortSpec(BaseModel):
    column: str = Field(..., min_length=1, max_length=200)
    direction: SortDirection = "asc"


class MetricSpec(BaseModel):
    column: str | None = Field(default=None, max_length=200)
    aggregation: AggregationType
    alias: str | None = Field(default=None, max_length=120)


class RowsQueryRequest(BaseModel):
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=50, ge=1, le=500)
    search: str = Field(default="", max_length=200)
    sort: list[SortSpec] = Field(default_factory=list, max_length=5)
    filters: list[FilterCondition] = Field(default_factory=list, max_length=25)
    columns: list[str] | None = None


class ChartSpecification(BaseModel):
    chart_type: ChartType
    title: str = Field(..., min_length=1, max_length=200)
    x: str | None = Field(default=None, max_length=200)
    y: str | None = Field(default=None, max_length=200)
    group_by: str | None = Field(default=None, max_length=200)
    aggregation: AggregationType = "sum"
    date_granularity: DateGranularity | None = None
    sort: Literal["none", "asc", "desc", "value_asc", "value_desc", "label_asc", "label_desc"] = "desc"
    limit: int = Field(default=20, ge=1, le=200)
    bins: int = Field(default=15, ge=5, le=60)
    filters: list[FilterCondition] = Field(default_factory=list, max_length=25)
    x_label: str | None = Field(default=None, max_length=120)
    y_label: str | None = Field(default=None, max_length=120)
    palette: str = Field(default="rowhouse", max_length=40)
    show_legend: bool = True


class AggregateQueryRequest(BaseModel):
    group_by: list[str] = Field(default_factory=list, max_length=5)
    date_column: str | None = Field(default=None, max_length=200)
    date_granularity: DateGranularity | None = None
    metrics: list[MetricSpec] = Field(..., min_length=1, max_length=10)
    filters: list[FilterCondition] = Field(default_factory=list, max_length=25)
    sort: list[SortSpec] = Field(default_factory=list, max_length=5)
    limit: int = Field(default=50, ge=1, le=1000)


class StructuredQueryPlan(BaseModel):
    """Restricted, non-executable analytics plan produced by Adaption."""

    operation: Literal["aggregate", "rows", "summary", "clarify", "unsupported"]
    explanation: str = ""
    clarification_question: str | None = None
    select_columns: list[str] = Field(default_factory=list, max_length=25)
    group_by: list[str] = Field(default_factory=list, max_length=4)
    date_column: str | None = None
    date_granularity: DateGranularity | None = None
    metrics: list[MetricSpec] = Field(default_factory=list, max_length=6)
    filters: list[FilterCondition] = Field(default_factory=list, max_length=20)
    sort: list[SortSpec] = Field(default_factory=list, max_length=4)
    limit: int = Field(default=25, ge=1, le=500)
    include_percentage: bool = False
    recommended_chart: ChartSpecification | None = None
