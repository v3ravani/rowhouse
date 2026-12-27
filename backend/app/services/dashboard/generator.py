"""Schema-aware automatic dashboard, KPI, recommendation, and evidence generator."""

from __future__ import annotations

from typing import Any

import pandas as pd

from app.schemas.analytics import ChartSpecification, FilterCondition
from app.services.analytics.engine import (
    DATE_DTYPES,
    NUMERIC_DTYPES,
    apply_filters,
    compute_chart_data,
)
from app.services.profiling.profiler import compute_dataset_profile


def _pick_metric_col(numeric_cols: list[str], preferred: tuple[str, ...]) -> str | None:
    lower_map = {c.lower(): c for c in numeric_cols}
    for key in preferred:
        for low, orig in lower_map.items():
            if key in low:
                return orig
    return numeric_cols[0] if numeric_cols else None


def _pick_category_col(cat_cols: list[str], schema_map: dict[str, dict[str, Any]], preferred: tuple[str, ...]) -> str | None:
    usable = [c for c in cat_cols if 2 <= schema_map[c].get("unique_count", 0) <= 30]
    if not usable:
        return cat_cols[0] if cat_cols else None
    lower_map = {c.lower(): c for c in usable}
    for key in preferred:
        for low, orig in lower_map.items():
            if key in low:
                return orig
    return usable[0]


def generate_kpis(
    df: pd.DataFrame,
    schema: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Generate meaningful deterministic KPIs adapted to the actual dataset schema."""
    total_rows = len(df)
    total_cols = len(df.columns)
    kpis: list[dict[str, Any]] = [
        {
            "id": "total_records",
            "label": "Total records",
            "value": total_rows,
            "format": "integer",
            "subtitle": f"{total_cols} columns",
        }
    ]

    if total_rows == 0:
        return kpis

    numeric_cols = [c["name"] for c in schema if c["dtype"] in NUMERIC_DTYPES]
    missing_cells = int(df.isna().sum().sum())
    missing_pct = round((missing_cells / max(total_rows * total_cols, 1)) * 100, 2)

    rev_col = _pick_metric_col(numeric_cols, ("revenue", "sales", "amount", "total", "income"))
    profit_col = _pick_metric_col(numeric_cols, ("profit", "margin", "net"))
    qty_col = _pick_metric_col(numeric_cols, ("quantity", "qty", "units", "count"))

    # Add primary revenue/total metric if present
    added_cols: set[str] = set()
    if rev_col and rev_col not in added_cols:
        s = pd.to_numeric(df[rev_col], errors="coerce").dropna()
        if len(s) > 0:
            kpis.append(
                {
                    "id": f"sum_{rev_col}",
                    "label": f"Total {rev_col.replace('_', ' ')}",
                    "value": round(float(s.sum()), 2),
                    "format": "decimal",
                    "subtitle": f"Avg {s.mean():,.2f} per row",
                    "column": rev_col,
                }
            )
            added_cols.add(rev_col)

    if profit_col and profit_col not in added_cols:
        s = pd.to_numeric(df[profit_col], errors="coerce").dropna()
        if len(s) > 0:
            neg_count = int((s < 0).sum())
            subtitle = f"{neg_count:,} negative rows" if neg_count > 0 else f"Avg {s.mean():,.2f}"
            kpis.append(
                {
                    "id": f"sum_{profit_col}",
                    "label": f"Total {profit_col.replace('_', ' ')}",
                    "value": round(float(s.sum()), 2),
                    "format": "decimal",
                    "subtitle": subtitle,
                    "column": profit_col,
                }
            )
            added_cols.add(profit_col)

    if qty_col and qty_col not in added_cols:
        s = pd.to_numeric(df[qty_col], errors="coerce").dropna()
        if len(s) > 0:
            kpis.append(
                {
                    "id": f"sum_{qty_col}",
                    "label": f"Total {qty_col.replace('_', ' ')}",
                    "value": round(float(s.sum()), 2),
                    "format": "integer" if float(s.sum()).is_integer() else "decimal",
                    "subtitle": f"Avg {s.mean():,.2f} per row",
                    "column": qty_col,
                }
            )
            added_cols.add(qty_col)

    # If generic dataset with other numeric columns, show average of first unused numeric column
    if len(kpis) < 4:
        for col in numeric_cols:
            if col in added_cols:
                continue
            s = pd.to_numeric(df[col], errors="coerce").dropna()
            if len(s) > 0:
                kpis.append(
                    {
                        "id": f"avg_{col}",
                        "label": f"Avg {col.replace('_', ' ')}",
                        "value": round(float(s.mean()), 2),
                        "format": "decimal",
                        "subtitle": f"Range {s.min():,.2f} – {s.max():,.2f}",
                        "column": col,
                    }
                )
                added_cols.add(col)
            if len(kpis) >= 4:
                break

    # Data completeness KPI
    kpis.append(
        {
            "id": "missing_pct",
            "label": "Missing values",
            "value": missing_pct,
            "format": "percent",
            "subtitle": f"{missing_cells:,} empty cells",
        }
    )
    return kpis[:5]


def generate_auto_chart_specs(schema: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Build deterministic schema-aware visualization specifications."""
    schema_map = {c["name"]: c for c in schema}
    numeric_cols = [c["name"] for c in schema if c["dtype"] in NUMERIC_DTYPES]
    cat_cols = [c["name"] for c in schema if c["dtype"] == "categorical"]
    date_cols = [c["name"] for c in schema if c["dtype"] in DATE_DTYPES]

    primary_metric = _pick_metric_col(numeric_cols, ("revenue", "sales", "amount", "total", "value", "score", "price"))
    secondary_metric = next((c for c in numeric_cols if c != primary_metric), None)
    primary_cat = _pick_category_col(cat_cols, schema_map, ("region", "category", "department", "type", "group", "segment"))
    secondary_cat = next(
        (c for c in cat_cols if c != primary_cat and 2 <= schema_map[c].get("unique_count", 0) <= 10),
        None,
    )
    date_col = date_cols[0] if date_cols else None

    specs: list[dict[str, Any]] = []

    if date_col and primary_metric:
        specs.append(
            {
                "id": "auto_trend",
                "reason": f"Time series of {primary_metric} over {date_col}.",
                "spec": ChartSpecification(
                    chart_type="line",
                    title=f"{primary_metric.replace('_', ' ').title()} Over Time",
                    x=date_col,
                    y=primary_metric,
                    aggregation="sum",
                    date_granularity="month",
                    sort="label_asc",
                    limit=36,
                    x_label=date_col,
                    y_label=primary_metric,
                ).model_dump(),
            }
        )
    elif date_col:
        specs.append(
            {
                "id": "auto_date_count",
                "reason": f"Record volume over {date_col}.",
                "spec": ChartSpecification(
                    chart_type="area",
                    title=f"Records Over Time ({date_col.replace('_', ' ').title()})",
                    x=date_col,
                    aggregation="count",
                    date_granularity="month",
                    sort="label_asc",
                    limit=36,
                ).model_dump(),
            }
        )

    if primary_cat and primary_metric:
        specs.append(
            {
                "id": "auto_cat_bar",
                "reason": f"Compares total {primary_metric} across {primary_cat}.",
                "spec": ChartSpecification(
                    chart_type="bar",
                    title=f"{primary_metric.replace('_', ' ').title()} by {primary_cat.replace('_', ' ').title()}",
                    x=primary_cat,
                    y=primary_metric,
                    aggregation="sum",
                    sort="value_desc",
                    limit=12,
                    x_label=primary_cat,
                    y_label=primary_metric,
                ).model_dump(),
            }
        )
    elif primary_cat:
        specs.append(
            {
                "id": "auto_cat_count",
                "reason": f"Frequency distribution of {primary_cat}.",
                "spec": ChartSpecification(
                    chart_type="bar",
                    title=f"Records by {primary_cat.replace('_', ' ').title()}",
                    x=primary_cat,
                    aggregation="count",
                    sort="value_desc",
                    limit=12,
                ).model_dump(),
            }
        )

    if secondary_cat and primary_metric:
        specs.append(
            {
                "id": "auto_donut",
                "reason": f"Composition share across {secondary_cat} categories.",
                "spec": ChartSpecification(
                    chart_type="donut",
                    title=f"Share of {primary_metric.replace('_', ' ').title()} by {secondary_cat.replace('_', ' ').title()}",
                    x=secondary_cat,
                    y=primary_metric,
                    aggregation="sum",
                    sort="value_desc",
                    limit=8,
                ).model_dump(),
            }
        )
    elif secondary_cat:
        specs.append(
            {
                "id": "auto_donut_count",
                "reason": f"Category share of {secondary_cat}.",
                "spec": ChartSpecification(
                    chart_type="donut",
                    title=f"Distribution of {secondary_cat.replace('_', ' ').title()}",
                    x=secondary_cat,
                    aggregation="count",
                    sort="value_desc",
                    limit=8,
                ).model_dump(),
            }
        )

    if primary_metric:
        specs.append(
            {
                "id": "auto_hist",
                "reason": f"Value spread and skew of {primary_metric}.",
                "spec": ChartSpecification(
                    chart_type="histogram",
                    title=f"Distribution of {primary_metric.replace('_', ' ').title()}",
                    x=primary_metric,
                    bins=15,
                    x_label=primary_metric,
                    y_label="Count",
                ).model_dump(),
            }
        )

    if primary_metric and secondary_metric:
        specs.append(
            {
                "id": "auto_scatter",
                "reason": f"Relationship between {primary_metric} and {secondary_metric}.",
                "spec": ChartSpecification(
                    chart_type="scatter",
                    title=f"{primary_metric.replace('_', ' ').title()} vs {secondary_metric.replace('_', ' ').title()}",
                    x=primary_metric,
                    y=secondary_metric,
                    limit=20,
                    x_label=primary_metric,
                    y_label=secondary_metric,
                ).model_dump(),
            }
        )

    return specs


def build_dashboard_payload(
    df: pd.DataFrame,
    schema: list[dict[str, Any]],
    filters: list[FilterCondition],
    hidden_auto_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Compute filtered KPIs and automatic charts for a dataset dashboard."""
    filtered = apply_filters(df, filters)
    kpis = generate_kpis(filtered, schema)
    hidden = set(hidden_auto_ids or [])
    auto_charts: list[dict[str, Any]] = []
    for item in generate_auto_chart_specs(schema):
        if item["id"] in hidden:
            continue
        spec = ChartSpecification.model_validate(item["spec"])
        try:
            chart_result = compute_chart_data(filtered, spec, schema=schema)
            auto_charts.append(
                {
                    "id": item["id"],
                    "reason": item["reason"],
                    "chart": chart_result,
                }
            )
        except Exception:
            # Skip charts incompatible with current filtered slice (e.g., negative donut values)
            continue

    date_cols = [c["name"] for c in schema if c["dtype"] in DATE_DTYPES]
    return {
        "kpis": kpis,
        "auto_charts": auto_charts,
        "total_rows": len(df),
        "filtered_rows": len(filtered),
        "date_columns": date_cols,
    }


def generate_baseline_suggestions(schema: list[dict[str, Any]]) -> list[str]:
    """Deterministic contextual questions derived from real dataset columns."""
    schema_map = {c["name"]: c for c in schema}
    numeric_cols = [c["name"] for c in schema if c["dtype"] in NUMERIC_DTYPES]
    cat_cols = [c["name"] for c in schema if c["dtype"] == "categorical"]
    date_cols = [c["name"] for c in schema if c["dtype"] in DATE_DTYPES]

    primary_num = _pick_metric_col(numeric_cols, ("revenue", "sales", "amount", "profit", "value", "score"))
    primary_cat = _pick_category_col(cat_cols, schema_map, ("region", "category", "department", "segment", "type"))
    alt_cat = next((c for c in cat_cols if c != primary_cat), None)
    alt_num = next((c for c in numeric_cols if c != primary_num), None)

    questions: list[str] = []
    if primary_cat and primary_num:
        questions.append(f"Which {primary_cat} has the highest total {primary_num}?")
    if date_cols and primary_num:
        questions.append(f"Show monthly {primary_num} trends.")
    if alt_cat and alt_num:
        questions.append(f"Compare average {alt_num} across {alt_cat}.")
    elif alt_cat and primary_num:
        questions.append(f"Which {alt_cat} has the lowest total {primary_num}?")
    if primary_num:
        questions.append(f"What are the summary statistics for {primary_num}?")
    questions.append("How many rows have missing values?")
    return questions[:6]


def build_insights_evidence(df: pd.DataFrame, schema: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute bounded, deterministic statistical evidence for Adaption insight generation."""
    profile = compute_dataset_profile(df, schema)
    summary = profile["summary"]
    schema_map = {c["name"]: c for c in schema}
    numeric_cols = [c["name"] for c in schema if c["dtype"] in NUMERIC_DTYPES]
    cat_cols = [c["name"] for c in schema if c["dtype"] == "categorical"]
    date_cols = [c["name"] for c in schema if c["dtype"] in DATE_DTYPES]

    primary_num = _pick_metric_col(numeric_cols, ("revenue", "sales", "amount", "total", "value"))
    secondary_num = next((c for c in numeric_cols if c != primary_num), None)

    breakdowns: list[dict[str, Any]] = []
    if primary_num:
        for cat in cat_cols[:3]:
            if 2 <= schema_map[cat].get("unique_count", 0) <= 25:
                grp = (
                    df.groupby(cat, dropna=True)[primary_num]
                    .agg(["count", "sum", "mean"])
                    .sort_values("sum", ascending=False)
                )
                if len(grp) >= 2:
                    breakdowns.append(
                        {
                            "dimension": cat,
                            "metric": primary_num,
                            "top": [
                                {
                                    "label": str(idx),
                                    "count": int(row["count"]),
                                    "sum": round(float(row["sum"]), 2),
                                    "avg": round(float(row["mean"]), 2),
                                }
                                for idx, row in grp.head(5).iterrows()
                            ],
                            "bottom": {
                                "label": str(grp.index[-1]),
                                "count": int(grp.iloc[-1]["count"]),
                                "sum": round(float(grp.iloc[-1]["sum"]), 2),
                                "avg": round(float(grp.iloc[-1]["mean"]), 2),
                            },
                        }
                    )

    monthly_trend: list[dict[str, Any]] = []
    if date_cols and primary_num:
        dt_s = pd.to_datetime(df[date_cols[0]], errors="coerce", format="mixed")
        tmp = pd.DataFrame({"period": dt_s.dt.strftime("%Y-%m"), "val": pd.to_numeric(df[primary_num], errors="coerce")}).dropna()
        if len(tmp) > 0:
            by_month = tmp.groupby("period")["val"].agg(["count", "sum"]).sort_index().tail(18)
            monthly_trend = [
                {"period": str(p), "count": int(r["count"]), "sum": round(float(r["sum"]), 2)}
                for p, r in by_month.iterrows()
            ]

    missing_columns = [
        {"column": c["name"], "missing_count": c["missing_count"], "missing_pct": c["missing_percentage"]}
        for c in profile["columns"]
        if c["missing_count"] > 0
    ]
    outlier_columns = [
        {
            "column": c["name"],
            "outlier_count": c["numeric"]["outlier_count"],
            "lower_bound": c["numeric"]["outlier_lower_bound"],
            "upper_bound": c["numeric"]["outlier_upper_bound"],
        }
        for c in profile["columns"]
        if "numeric" in c and c["numeric"].get("outlier_count", 0) > 0
    ]

    negative_metrics: list[dict[str, Any]] = []
    for col in (primary_num, secondary_num):
        if not col:
            continue
        vals = pd.to_numeric(df[col], errors="coerce").dropna()
        neg = int((vals < 0).sum())
        if neg > 0:
            negative_metrics.append({"column": col, "negative_count": neg, "negative_pct": round((neg / max(len(vals), 1)) * 100, 2)})

    return {
        "summary": summary,
        "primary_metric": primary_num,
        "secondary_metric": secondary_num,
        "breakdowns": breakdowns,
        "monthly_trend": monthly_trend,
        "date_column": date_cols[0] if date_cols else None,
        "missing_columns": missing_columns[:8],
        "outlier_columns": outlier_columns[:8],
        "negative_metrics": negative_metrics,
        "strongest_correlations": profile["correlations"].get("pairs", [])[:5],
    }


def generate_baseline_insights(evidence: dict[str, Any]) -> list[dict[str, Any]]:
    """Deterministic evidence-backed insights fallback when AI is unavailable."""
    insights: list[dict[str, Any]] = []
    summary = evidence["summary"]
    for b in evidence.get("breakdowns", [])[:2]:
        top = b["top"][0]
        bottom = b["bottom"]
        insights.append(
            {
                "title": f"{top['label']} leads {b['metric'].replace('_', ' ')} by {b['dimension'].replace('_', ' ')}",
                "explanation": (
                    f"Across {b['dimension']}, '{top['label']}' recorded the highest total {b['metric']} "
                    f"({top['sum']:,.2f} over {top['count']:,} rows), while '{bottom['label']}' recorded the lowest "
                    f"({bottom['sum']:,.2f} over {bottom['count']:,} rows)."
                ),
                "category": "performance",
                "relevant_columns": [b["dimension"], b["metric"]],
                "evidence": f"Top: {top['sum']:,.2f} · Bottom: {bottom['sum']:,.2f}",
                "suggested_chart": ChartSpecification(
                    chart_type="bar",
                    title=f"{b['metric'].replace('_', ' ').title()} by {b['dimension'].replace('_', ' ').title()}",
                    x=b["dimension"],
                    y=b["metric"],
                    aggregation="sum",
                    sort="value_desc",
                    limit=12,
                ).model_dump(),
            }
        )

    trend = evidence.get("monthly_trend", [])
    if len(trend) >= 2 and evidence.get("primary_metric") and evidence.get("date_column"):
        peak = max(trend, key=lambda r: r["sum"])
        trough = min(trend, key=lambda r: r["sum"])
        insights.append(
            {
                "title": f"Peak monthly {evidence['primary_metric'].replace('_', ' ')} in {peak['period']}",
                "explanation": (
                    f"Monthly totals peaked in {peak['period']} ({peak['sum']:,.2f}) and were lowest in "
                    f"{trough['period']} ({trough['sum']:,.2f})."
                ),
                "category": "trend",
                "relevant_columns": [evidence["date_column"], evidence["primary_metric"]],
                "evidence": f"Peak: {peak['period']} ({peak['sum']:,.2f}) · Low: {trough['period']} ({trough['sum']:,.2f})",
                "suggested_chart": ChartSpecification(
                    chart_type="line",
                    title=f"Monthly {evidence['primary_metric'].replace('_', ' ').title()}",
                    x=evidence["date_column"],
                    y=evidence["primary_metric"],
                    aggregation="sum",
                    date_granularity="month",
                    sort="label_asc",
                    limit=36,
                ).model_dump(),
            }
        )

    if summary["missing_value_count"] > 0 or summary["duplicate_row_count"] > 0:
        insights.append(
            {
                "title": "Data quality issues detected",
                "explanation": (
                    f"The active dataset contains {summary['missing_value_count']:,} missing cells "
                    f"({summary['missing_value_percentage']}%) and {summary['duplicate_row_count']:,} duplicate rows "
                    f"({summary['duplicate_percentage']}%)."
                ),
                "category": "quality",
                "relevant_columns": [m["column"] for m in evidence.get("missing_columns", [])[:4]],
                "evidence": f"Quality score: {summary['quality_score']}/100 ({summary['quality_label']})",
                "suggested_chart": None,
            }
        )

    for corr in evidence.get("strongest_correlations", [])[:1]:
        if corr["abs_correlation"] >= 0.5:
            insights.append(
                {
                    "title": f"Strong correlation: {corr['col_a']} and {corr['col_b']}",
                    "explanation": (
                        f"Pearson correlation between {corr['col_a']} and {corr['col_b']} is {corr['correlation']:.2f}. "
                        "This reflects linear association only and does not imply causation."
                    ),
                    "category": "correlation",
                    "relevant_columns": [corr["col_a"], corr["col_b"]],
                    "evidence": f"r = {corr['correlation']:.2f}",
                    "suggested_chart": ChartSpecification(
                        chart_type="scatter",
                        title=f"{corr['col_a'].replace('_', ' ').title()} vs {corr['col_b'].replace('_', ' ').title()}",
                        x=corr["col_a"],
                        y=corr["col_b"],
                        limit=20,
                    ).model_dump(),
                }
            )
    return insights
