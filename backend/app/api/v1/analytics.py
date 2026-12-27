"""Explorer, profiling, dashboard, aggregation, and saved charts endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.errors import RowhouseError
from app.db.session import get_db
from app.models.entities import (
    CachedProfile,
    DashboardConfiguration,
    SavedChart,
)
from app.schemas.analytics import (
    AggregateQueryRequest,
    ChartSpecification,
    FilterCondition,
    RowsQueryRequest,
)
from app.schemas.resources import (
    DashboardUpdateRequest,
    SavedChartCreate,
    SavedChartResponse,
    SavedChartUpdate,
)
from app.services.analytics.engine import compute_chart_data, execute_aggregation, query_rows
from app.services.dashboard.generator import build_dashboard_payload
from app.services.datasets.helpers import get_dataset_or_404, load_active_dataframe
from app.services.profiling.profiler import compute_dataset_profile, profile_column

router = APIRouter()


@router.post("/datasets/{dataset_id}/rows/query")
def query_dataset_rows(
    dataset_id: str,
    payload: RowsQueryRequest,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    dataset = get_dataset_or_404(db, dataset_id)
    df, version = load_active_dataframe(db, dataset)
    result = query_rows(df, payload)
    result["dataset_version_id"] = version.id
    result["dataset_version_number"] = version.version_number
    return result


@router.post("/datasets/{dataset_id}/query")
def query_dataset_alias(
    dataset_id: str,
    payload: RowsQueryRequest,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    return query_dataset_rows(dataset_id, payload, db)


@router.post("/datasets/{dataset_id}/aggregate")
def aggregate_dataset(
    dataset_id: str,
    payload: AggregateQueryRequest,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    dataset = get_dataset_or_404(db, dataset_id)
    df, version = load_active_dataframe(db, dataset)
    result = execute_aggregation(df, payload, schema=version.columns_schema)
    result["dataset_version_id"] = version.id
    return result


@router.get("/datasets/{dataset_id}/profile")
def get_dataset_profile(dataset_id: str, db: Session = Depends(get_db)) -> dict[str, object]:
    dataset = get_dataset_or_404(db, dataset_id)
    df, version = load_active_dataframe(db, dataset)
    cached = (
        db.query(CachedProfile)
        .filter(
            CachedProfile.dataset_id == dataset.id,
            CachedProfile.dataset_version_id == version.id,
        )
        .first()
    )
    if cached:
        data = dict(cached.profile_data)
        data["dataset_version_id"] = version.id
        data["dataset_version_number"] = version.version_number
        return data

    profile = compute_dataset_profile(df, schema=version.columns_schema)
    db.add(
        CachedProfile(
            dataset_id=dataset.id,
            dataset_version_id=version.id,
            profile_data=profile,
        )
    )
    db.commit()
    profile["dataset_version_id"] = version.id
    profile["dataset_version_number"] = version.version_number
    return profile


@router.post("/datasets/{dataset_id}/profile/refresh")
def refresh_dataset_profile(dataset_id: str, db: Session = Depends(get_db)) -> dict[str, object]:
    dataset = get_dataset_or_404(db, dataset_id)
    df, version = load_active_dataframe(db, dataset)
    db.query(CachedProfile).filter(
        CachedProfile.dataset_id == dataset.id,
        CachedProfile.dataset_version_id == version.id,
    ).delete()
    profile = compute_dataset_profile(df, schema=version.columns_schema)
    db.add(
        CachedProfile(
            dataset_id=dataset.id,
            dataset_version_id=version.id,
            profile_data=profile,
        )
    )
    db.commit()
    profile["dataset_version_id"] = version.id
    profile["dataset_version_number"] = version.version_number
    return profile


@router.get("/datasets/{dataset_id}/columns/{column}/profile")
def get_column_profile(
    dataset_id: str,
    column: str,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    dataset = get_dataset_or_404(db, dataset_id)
    df, version = load_active_dataframe(db, dataset)
    if column not in df.columns:
        raise RowhouseError("INVALID_COLUMN", f"Column '{column}' does not exist.", status_code=400)
    col_meta = next((c for c in (version.columns_schema or []) if c["name"] == column), {"name": column, "dtype": "unknown"})
    return profile_column(df, column, col_meta)


def _get_or_init_dashboard_config(db: Session, dataset_id: str, project_id: str) -> DashboardConfiguration:
    cfg = db.query(DashboardConfiguration).filter(DashboardConfiguration.dataset_id == dataset_id).first()
    if not cfg:
        cfg = DashboardConfiguration(
            project_id=project_id,
            dataset_id=dataset_id,
            configuration={"chart_order": [], "hidden_auto_charts": [], "default_filters": []},
        )
        db.add(cfg)
        db.commit()
        db.refresh(cfg)
    return cfg


@router.get("/datasets/{dataset_id}/dashboard")
def get_dashboard(dataset_id: str, db: Session = Depends(get_db)) -> dict[str, object]:
    dataset = get_dataset_or_404(db, dataset_id)
    df, version = load_active_dataframe(db, dataset)
    cfg = _get_or_init_dashboard_config(db, dataset.id, dataset.project_id)
    conf = cfg.configuration or {}
    default_filters = [FilterCondition.model_validate(f) for f in conf.get("default_filters", [])]
    valid_filters = [f for f in default_filters if f.column in df.columns]

    payload = build_dashboard_payload(
        df,
        version.columns_schema or [],
        filters=valid_filters,
        hidden_auto_ids=conf.get("hidden_auto_charts", []),
    )

    saved = (
        db.query(SavedChart)
        .filter(SavedChart.dataset_id == dataset.id, SavedChart.show_on_dashboard.is_(True))
        .order_by(SavedChart.dashboard_position.asc(), SavedChart.created_at.asc())
        .all()
    )
    saved_items: list[dict[str, object]] = []
    for chart in saved:
        try:
            spec = ChartSpecification.model_validate(chart.chart_specification)
            computed = compute_chart_data(df, spec, extra_filters=valid_filters, schema=version.columns_schema)
            saved_items.append(
                {
                    "id": chart.id,
                    "title": chart.title,
                    "chart_specification": chart.chart_specification,
                    "dashboard_position": chart.dashboard_position,
                    "computed": computed,
                }
            )
        except RowhouseError as exc:
            saved_items.append(
                {
                    "id": chart.id,
                    "title": chart.title,
                    "chart_specification": chart.chart_specification,
                    "dashboard_position": chart.dashboard_position,
                    "error": exc.message,
                }
            )

    payload["saved_charts"] = saved_items
    payload["configuration"] = conf
    payload["dataset_version_id"] = version.id
    payload["dataset_version_number"] = version.version_number
    return payload


@router.post("/datasets/{dataset_id}/dashboard/generate")
def generate_filtered_dashboard(
    dataset_id: str,
    filters: list[FilterCondition] | None = None,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    dataset = get_dataset_or_404(db, dataset_id)
    df, version = load_active_dataframe(db, dataset)
    cfg = _get_or_init_dashboard_config(db, dataset.id, dataset.project_id)
    conf = cfg.configuration or {}
    active_filters = filters or []
    payload = build_dashboard_payload(
        df,
        version.columns_schema or [],
        filters=active_filters,
        hidden_auto_ids=conf.get("hidden_auto_charts", []),
    )
    saved = (
        db.query(SavedChart)
        .filter(SavedChart.dataset_id == dataset.id, SavedChart.show_on_dashboard.is_(True))
        .order_by(SavedChart.dashboard_position.asc(), SavedChart.created_at.asc())
        .all()
    )
    saved_items: list[dict[str, object]] = []
    for chart in saved:
        try:
            spec = ChartSpecification.model_validate(chart.chart_specification)
            computed = compute_chart_data(df, spec, extra_filters=active_filters, schema=version.columns_schema)
            saved_items.append(
                {
                    "id": chart.id,
                    "title": chart.title,
                    "chart_specification": chart.chart_specification,
                    "dashboard_position": chart.dashboard_position,
                    "computed": computed,
                }
            )
        except RowhouseError as exc:
            saved_items.append(
                {
                    "id": chart.id,
                    "title": chart.title,
                    "chart_specification": chart.chart_specification,
                    "dashboard_position": chart.dashboard_position,
                    "error": exc.message,
                }
            )
    payload["saved_charts"] = saved_items
    payload["configuration"] = conf
    payload["dataset_version_id"] = version.id
    payload["dataset_version_number"] = version.version_number
    return payload


@router.put("/datasets/{dataset_id}/dashboard")
def update_dashboard_config(
    dataset_id: str,
    payload: DashboardUpdateRequest,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    dataset = get_dataset_or_404(db, dataset_id)
    cfg = _get_or_init_dashboard_config(db, dataset.id, dataset.project_id)
    cfg.configuration = payload.model_dump()
    if payload.chart_order:
        for idx, chart_id in enumerate(payload.chart_order):
            chart = db.get(SavedChart, chart_id)
            if chart and chart.dataset_id == dataset.id:
                chart.dashboard_position = idx
    db.commit()
    db.refresh(cfg)
    return cfg.configuration


@router.post("/datasets/{dataset_id}/charts/preview")
def preview_chart(
    dataset_id: str,
    spec: ChartSpecification,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    dataset = get_dataset_or_404(db, dataset_id)
    df, version = load_active_dataframe(db, dataset)
    result = compute_chart_data(df, spec, schema=version.columns_schema)
    result["dataset_version_id"] = version.id
    return result


@router.get("/datasets/{dataset_id}/charts", response_model=list[SavedChartResponse])
def list_saved_charts(dataset_id: str, db: Session = Depends(get_db)) -> list[SavedChart]:
    get_dataset_or_404(db, dataset_id)
    return (
        db.query(SavedChart)
        .filter(SavedChart.dataset_id == dataset_id)
        .order_by(SavedChart.dashboard_position.asc(), SavedChart.created_at.desc())
        .all()
    )


@router.post("/datasets/{dataset_id}/charts", response_model=SavedChartResponse, status_code=status.HTTP_201_CREATED)
def create_saved_chart(
    dataset_id: str,
    payload: SavedChartCreate,
    db: Session = Depends(get_db),
) -> SavedChart:
    dataset = get_dataset_or_404(db, dataset_id)
    df, version = load_active_dataframe(db, dataset)
    # Validate chart specification against real active dataset
    compute_chart_data(df, payload.chart_specification, schema=version.columns_schema)
    count = db.query(SavedChart).filter(SavedChart.dataset_id == dataset.id).count()
    chart = SavedChart(
        project_id=dataset.project_id,
        dataset_id=dataset.id,
        dataset_version_id=version.id,
        title=payload.title.strip(),
        chart_specification=payload.chart_specification.model_dump(),
        dashboard_position=count,
        show_on_dashboard=payload.show_on_dashboard,
    )
    db.add(chart)
    db.commit()
    db.refresh(chart)
    return chart


@router.get("/charts/{chart_id}")
def get_saved_chart(chart_id: str, db: Session = Depends(get_db)) -> dict[str, object]:
    chart = db.get(SavedChart, chart_id)
    if not chart:
        raise RowhouseError("CHART_NOT_FOUND", "Saved chart not found.", status_code=404)
    dataset = get_dataset_or_404(db, chart.dataset_id)
    df, version = load_active_dataframe(db, dataset)
    spec = ChartSpecification.model_validate(chart.chart_specification)
    computed = compute_chart_data(df, spec, schema=version.columns_schema)
    return {
        **SavedChartResponse.model_validate(chart).model_dump(),
        "computed": computed,
    }


@router.patch("/charts/{chart_id}", response_model=SavedChartResponse)
def update_saved_chart(
    chart_id: str,
    payload: SavedChartUpdate,
    db: Session = Depends(get_db),
) -> SavedChart:
    chart = db.get(SavedChart, chart_id)
    if not chart:
        raise RowhouseError("CHART_NOT_FOUND", "Saved chart not found.", status_code=404)
    if payload.title is not None:
        chart.title = payload.title.strip()
    if payload.chart_specification is not None:
        dataset = get_dataset_or_404(db, chart.dataset_id)
        df, version = load_active_dataframe(db, dataset)
        compute_chart_data(df, payload.chart_specification, schema=version.columns_schema)
        chart.chart_specification = payload.chart_specification.model_dump()
        chart.dataset_version_id = version.id
    if payload.dashboard_position is not None:
        chart.dashboard_position = payload.dashboard_position
    if payload.show_on_dashboard is not None:
        chart.show_on_dashboard = payload.show_on_dashboard
    db.commit()
    db.refresh(chart)
    return chart


@router.delete("/charts/{chart_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_saved_chart(chart_id: str, db: Session = Depends(get_db)) -> None:
    chart = db.get(SavedChart, chart_id)
    if not chart:
        raise RowhouseError("CHART_NOT_FOUND", "Saved chart not found.", status_code=404)
    db.delete(chart)
    db.commit()


@router.post("/charts/{chart_id}/duplicate", response_model=SavedChartResponse, status_code=status.HTTP_201_CREATED)
def duplicate_saved_chart(chart_id: str, db: Session = Depends(get_db)) -> SavedChart:
    chart = db.get(SavedChart, chart_id)
    if not chart:
        raise RowhouseError("CHART_NOT_FOUND", "Saved chart not found.", status_code=404)
    count = db.query(SavedChart).filter(SavedChart.dataset_id == chart.dataset_id).count()
    copy = SavedChart(
        project_id=chart.project_id,
        dataset_id=chart.dataset_id,
        dataset_version_id=chart.dataset_version_id,
        title=f"{chart.title} (Copy)",
        chart_specification=dict(chart.chart_specification),
        dashboard_position=count,
        show_on_dashboard=chart.show_on_dashboard,
    )
    db.add(copy)
    db.commit()
    db.refresh(copy)
    return copy
