"""Adaption-powered Ask Data, AI charts, insights, recommendations, suggestions, and conversations."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.errors import RowhouseError
from app.db.base import utc_now
from app.db.session import get_db
from app.models.entities import (
    CachedInsights,
    Conversation,
    ConversationMessage,
)
from app.schemas.analytics import (
    AggregateQueryRequest,
    ChartSpecification,
    RowsQueryRequest,
    StructuredQueryPlan,
)
from app.schemas.resources import AiChartRequest, AskRequest
from app.services.ai.adaption_service import (
    AdaptionService,
    build_safe_dataset_context,
)
from app.services.analytics.engine import (
    apply_filters,
    compute_chart_data,
    execute_aggregation,
    query_rows,
)
from app.services.dashboard.generator import (
    build_insights_evidence,
    generate_auto_chart_specs,
    generate_baseline_insights,
    generate_baseline_suggestions,
)
from app.services.datasets.helpers import get_dataset_or_404, load_active_dataframe

router = APIRouter()


def get_adaption_service() -> AdaptionService:
    return AdaptionService()


@router.get("/ai/status")
def get_ai_status(ai: AdaptionService = Depends(get_adaption_service)) -> dict[str, object]:
    return ai.status()


def _execute_plan(
    df: Any,
    schema: list[dict[str, Any]],
    plan: StructuredQueryPlan,
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Validate and execute a StructuredQueryPlan strictly via deterministic analytics functions."""
    total_rows = len(df)

    if plan.operation == "clarify":
        return {
            "columns": [],
            "rows": [],
            "filtered_rows": total_rows,
            "total_rows": total_rows,
            "needs_clarification": True,
        }, None

    if plan.operation == "unsupported":
        return {
            "columns": [],
            "rows": [],
            "filtered_rows": total_rows,
            "total_rows": total_rows,
            "unsupported": True,
        }, None

    if plan.operation == "rows":
        req = RowsQueryRequest(
            page=1,
            page_size=min(plan.limit, 100),
            filters=plan.filters,
            sort=plan.sort,
            columns=plan.select_columns or None,
        )
        res = query_rows(df, req)
        return {
            "columns": res["columns"],
            "rows": res["rows"],
            "filtered_rows": res["filtered_rows"],
            "total_rows": res["total_rows"],
        }, None

    # aggregate or summary
    metrics = list(plan.metrics)
    if not metrics:
        from app.schemas.analytics import MetricSpec

        metrics = [MetricSpec(column=None, aggregation="count", alias="row_count")]

    agg_req = AggregateQueryRequest(
        group_by=[] if plan.operation == "summary" else plan.group_by,
        date_column=None if plan.operation == "summary" else plan.date_column,
        date_granularity=plan.date_granularity,
        metrics=metrics,
        filters=plan.filters,
        sort=plan.sort,
        limit=plan.limit,
    )
    res = execute_aggregation(df, agg_req, schema=schema)

    # Optionally enrich percentage share for single primary metric grouped queries
    if plan.include_percentage and res["group_by"] and res["metrics"] and res["rows"]:
        m_col = res["metrics"][0]
        try:
            total = sum(float(r.get(m_col) or 0) for r in res["rows"])
            if total != 0:
                pct_col = f"{m_col}_pct"
                for r in res["rows"]:
                    val = float(r.get(m_col) or 0)
                    r[pct_col] = round((val / total) * 100, 2)
                res["columns"].append(pct_col)
        except (TypeError, ValueError):
            pass

    res["total_rows"] = total_rows

    computed_chart: dict[str, Any] | None = None
    if plan.recommended_chart is not None:
        try:
            # Apply the plan's filters if chart omitted them
            chart_spec = plan.recommended_chart
            if not chart_spec.filters and plan.filters:
                chart_spec = chart_spec.model_copy(update={"filters": plan.filters})
            computed_chart = compute_chart_data(df, chart_spec, schema=schema)
        except RowhouseError:
            computed_chart = None

    return res, computed_chart


@router.post("/datasets/{dataset_id}/ask")
def ask_data(
    dataset_id: str,
    payload: AskRequest,
    db: Session = Depends(get_db),
    ai: AdaptionService = Depends(get_adaption_service),
) -> dict[str, object]:
    """Answer a natural-language question via Adaption planning + deterministic execution."""
    dataset = get_dataset_or_404(db, dataset_id)
    df, version = load_active_dataframe(db, dataset)
    schema = version.columns_schema or []

    # Retrieve or create conversation
    conversation: Conversation | None = None
    if payload.conversation_id:
        conversation = db.get(Conversation, payload.conversation_id)
        if not conversation or conversation.dataset_id != dataset.id:
            raise RowhouseError("CONVERSATION_NOT_FOUND", "Conversation not found.", status_code=404)
    else:
        title = payload.question.strip()[:80] or "New conversation"
        conversation = Conversation(project_id=dataset.project_id, dataset_id=dataset.id, title=title)
        db.add(conversation)
        db.flush()

    # Build bounded follow-up context only from the same dataset version
    prior_messages = (
        db.query(ConversationMessage)
        .filter(ConversationMessage.conversation_id == conversation.id)
        .order_by(ConversationMessage.created_at.desc())
        .limit(6)
        .all()
    )
    history_context: list[dict[str, Any]] = []
    for m in reversed(prior_messages):
        if m.dataset_version_id and m.dataset_version_id != version.id:
            continue
        item: dict[str, Any] = {"role": m.role, "content": m.content[:300]}
        if m.query_plan:
            item["query_plan"] = m.query_plan
        history_context.append(item)

    safe_context = build_safe_dataset_context(
        df,
        schema,
        exclude_sensitive=payload.exclude_sensitive_columns,
    )

    plan, plan_usage = ai.plan_query(payload.question.strip(), safe_context, history=history_context)

    try:
        result, computed_chart = _execute_plan(df, schema, plan)
    except RowhouseError as exc:
        # Return clear domain error instead of fabricating numbers
        raise RowhouseError(
            "QUERY_PLAN_INVALID",
            f"Could not execute the interpreted query against this dataset: {exc.message}",
            status_code=400,
            details={"plan": plan.model_dump()},
        ) from exc

    if plan.operation == "clarify":
        answer_text = plan.clarification_question or plan.explanation or "Could you clarify which column or metric you want to analyze?"
        explain_usage: dict[str, Any] = {}
    elif plan.operation == "unsupported":
        answer_text = plan.explanation or "This dataset does not contain the columns needed to answer that question."
        explain_usage = {}
    else:
        answer_text, explain_usage = ai.explain_result(
            payload.question.strip(),
            plan,
            result.get("rows", []),
            int(result.get("filtered_rows", len(df))),
            len(df),
        )

    user_msg = ConversationMessage(
        conversation_id=conversation.id,
        role="user",
        content=payload.question.strip(),
        dataset_version_id=version.id,
    )
    assistant_msg = ConversationMessage(
        conversation_id=conversation.id,
        role="assistant",
        content=answer_text,
        query_plan=plan.model_dump(),
        result_metadata={
            "columns": result.get("columns", []),
            "rows": result.get("rows", [])[:50],
            "filtered_rows": result.get("filtered_rows", len(df)),
            "total_rows": len(df),
            "filters": [f.model_dump() for f in plan.filters],
            "operation": plan.operation,
            "redacted_columns": safe_context["redacted_columns"],
            "model": plan_usage.get("model"),
            "usage": {"plan": plan_usage, "explain": explain_usage},
        },
        chart_specification=computed_chart["spec"] if computed_chart else None,
        dataset_version_id=version.id,
    )
    db.add(user_msg)
    db.add(assistant_msg)
    conversation.updated_at = utc_now()
    db.commit()
    db.refresh(assistant_msg)

    return {
        "conversation_id": conversation.id,
        "conversation_title": conversation.title,
        "message_id": assistant_msg.id,
        "answer": answer_text,
        "plan": plan.model_dump(),
        "result": result,
        "chart": computed_chart,
        "dataset_version_id": version.id,
        "dataset_version_number": version.version_number,
        "model": plan_usage.get("model"),
        "redacted_columns": safe_context["redacted_columns"],
    }


@router.post("/datasets/{dataset_id}/ai/chart")
def generate_ai_chart(
    dataset_id: str,
    payload: AiChartRequest,
    db: Session = Depends(get_db),
    ai: AdaptionService = Depends(get_adaption_service),
) -> dict[str, object]:
    """Generate a validated, computed ChartSpecification from plain language via Adaption."""
    dataset = get_dataset_or_404(db, dataset_id)
    df, version = load_active_dataframe(db, dataset)
    schema = version.columns_schema or []
    context = build_safe_dataset_context(df, schema, exclude_sensitive=True)
    spec, usage = ai.generate_chart_spec(payload.prompt.strip(), context)
    if payload.filters:
        spec = spec.model_copy(update={"filters": list(spec.filters) + list(payload.filters)})
    computed = compute_chart_data(df, spec, schema=schema)
    return {
        "spec": spec.model_dump(),
        "chart": computed,
        "model": usage.get("model"),
        "dataset_version_number": version.version_number,
    }


@router.post("/datasets/{dataset_id}/ai/insights")
def generate_dataset_insights(
    dataset_id: str,
    refresh: bool = False,
    db: Session = Depends(get_db),
    ai: AdaptionService = Depends(get_adaption_service),
) -> dict[str, object]:
    """Generate grounded dataset insights using computed statistical evidence and Adaption."""
    dataset = get_dataset_or_404(db, dataset_id)
    df, version = load_active_dataframe(db, dataset)
    schema = version.columns_schema or []

    if not refresh:
        cached = (
            db.query(CachedInsights)
            .filter(
                CachedInsights.dataset_id == dataset.id,
                CachedInsights.dataset_version_id == version.id,
            )
            .first()
        )
        if cached:
            return {
                **cached.insights_data,
                "source": cached.source,
                "cached": True,
                "dataset_version_number": version.version_number,
            }

    evidence = build_insights_evidence(df, schema)
    context = build_safe_dataset_context(df, schema, exclude_sensitive=True, max_sample_rows=3)

    source = "adaption"
    model_used: str | None = None
    fallback_note: str | None = None
    if ai.is_configured:
        try:
            insights_list, usage = ai.generate_insights(evidence, context)
            model_used = usage.get("model")
            # Validate suggested charts deterministically; drop any invalid suggestion
            for item in insights_list:
                raw_chart = item.get("suggested_chart")
                if raw_chart:
                    try:
                        cs = ChartSpecification.model_validate(raw_chart)
                        compute_chart_data(df, cs, schema=schema)
                    except Exception:
                        item["suggested_chart"] = None
        except RowhouseError as exc:
            import logging

            logging.getLogger("rowhouse.ai").warning("Insights fallback (%s): %s", exc.code, exc.message)
            insights_list = generate_baseline_insights(evidence)
            source = "deterministic_fallback"
            fallback_note = exc.message
    else:
        insights_list = generate_baseline_insights(evidence)
        source = "deterministic_baseline"
        fallback_note = "Adaption API key not configured; showing deterministic statistical insights."

    stored_payload = {
        "insights": insights_list,
        "evidence_summary": evidence["summary"],
        "model": model_used,
        "note": fallback_note,
    }
    db.query(CachedInsights).filter(
        CachedInsights.dataset_id == dataset.id,
        CachedInsights.dataset_version_id == version.id,
    ).delete()
    db.add(
        CachedInsights(
            dataset_id=dataset.id,
            dataset_version_id=version.id,
            insights_data=stored_payload,
            source=source,
        )
    )
    db.commit()

    return {
        **stored_payload,
        "source": source,
        "cached": False,
        "dataset_version_number": version.version_number,
    }


@router.post("/datasets/{dataset_id}/ai/recommendations")
def get_chart_recommendations(
    dataset_id: str,
    use_ai: bool = True,
    db: Session = Depends(get_db),
    ai: AdaptionService = Depends(get_adaption_service),
) -> dict[str, object]:
    """Recommend useful visualizations using Adaption with deterministic baseline fallback."""
    dataset = get_dataset_or_404(db, dataset_id)
    df, version = load_active_dataframe(db, dataset)
    schema = version.columns_schema or []

    if use_ai and ai.is_configured:
        try:
            context = build_safe_dataset_context(df, schema, exclude_sensitive=True, max_sample_rows=3)
            raw_recs, usage = ai.generate_recommendations(context)
            validated: list[dict[str, object]] = []
            for rec in raw_recs:
                try:
                    cs = ChartSpecification.model_validate(rec["spec"])
                    compute_chart_data(df, cs, schema=schema)
                    validated.append({"title": rec["title"], "reason": rec["reason"], "spec": cs.model_dump()})
                except Exception:
                    continue
            if validated:
                return {"recommendations": validated, "source": "adaption", "model": usage.get("model")}
        except RowhouseError:
            pass

    baseline = []
    for item in generate_auto_chart_specs(schema):
        try:
            cs = ChartSpecification.model_validate(item["spec"])
            compute_chart_data(apply_filters(df, []), cs, schema=schema)
            baseline.append({"title": cs.title, "reason": item["reason"], "spec": cs.model_dump()})
        except Exception:
            continue
    return {"recommendations": baseline, "source": "deterministic_baseline", "model": None}


@router.post("/datasets/{dataset_id}/ai/suggestions")
def get_suggested_questions(
    dataset_id: str,
    use_ai: bool = False,
    db: Session = Depends(get_db),
    ai: AdaptionService = Depends(get_adaption_service),
) -> dict[str, object]:
    """Return contextual suggested questions tailored to the dataset's columns."""
    dataset = get_dataset_or_404(db, dataset_id)
    df, version = load_active_dataframe(db, dataset)
    schema = version.columns_schema or []

    if use_ai and ai.is_configured:
        try:
            context = build_safe_dataset_context(df, schema, exclude_sensitive=True, max_sample_rows=3)
            questions, usage = ai.generate_suggestions(context)
            return {"suggestions": questions, "source": "adaption", "model": usage.get("model")}
        except RowhouseError:
            pass

    return {
        "suggestions": generate_baseline_suggestions(schema),
        "source": "deterministic_baseline",
        "model": None,
    }


@router.get("/datasets/{dataset_id}/conversations")
def list_conversations(dataset_id: str, db: Session = Depends(get_db)) -> list[dict[str, object]]:
    get_dataset_or_404(db, dataset_id)
    convs = (
        db.query(Conversation)
        .filter(Conversation.dataset_id == dataset_id)
        .order_by(Conversation.updated_at.desc())
        .all()
    )
    return [
        {
            "id": c.id,
            "project_id": c.project_id,
            "dataset_id": c.dataset_id,
            "title": c.title,
            "message_count": len(c.messages),
            "created_at": c.created_at,
            "updated_at": c.updated_at,
        }
        for c in convs
    ]


@router.post("/datasets/{dataset_id}/conversations", status_code=status.HTTP_201_CREATED)
def create_conversation(dataset_id: str, db: Session = Depends(get_db)) -> dict[str, object]:
    dataset = get_dataset_or_404(db, dataset_id)
    conv = Conversation(project_id=dataset.project_id, dataset_id=dataset.id, title="New conversation")
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return {
        "id": conv.id,
        "project_id": conv.project_id,
        "dataset_id": conv.dataset_id,
        "title": conv.title,
        "messages": [],
        "created_at": conv.created_at,
        "updated_at": conv.updated_at,
    }


@router.get("/conversations/{conversation_id}")
def get_conversation(conversation_id: str, db: Session = Depends(get_db)) -> dict[str, object]:
    conv = db.get(Conversation, conversation_id)
    if not conv:
        raise RowhouseError("CONVERSATION_NOT_FOUND", "Conversation not found.", status_code=404)
    dataset = get_dataset_or_404(db, conv.dataset_id)
    return {
        "id": conv.id,
        "project_id": conv.project_id,
        "dataset_id": conv.dataset_id,
        "title": conv.title,
        "active_version_id": dataset.active_version_id,
        "created_at": conv.created_at,
        "updated_at": conv.updated_at,
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "query_plan": m.query_plan,
                "result_metadata": m.result_metadata,
                "chart_specification": m.chart_specification,
                "dataset_version_id": m.dataset_version_id,
                "is_stale_version": bool(m.dataset_version_id and m.dataset_version_id != dataset.active_version_id),
                "created_at": m.created_at,
            }
            for m in conv.messages
        ],
    }


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(conversation_id: str, db: Session = Depends(get_db)) -> None:
    conv = db.get(Conversation, conversation_id)
    if not conv:
        raise RowhouseError("CONVERSATION_NOT_FOUND", "Conversation not found.", status_code=404)
    db.delete(conv)
    db.commit()
