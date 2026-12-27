"""Mocked tests for Adaption AI integration, validation, grounding, privacy, and error handling."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from app.api.v1.ai import get_adaption_service
from app.core.errors import RowhouseError
from app.main import create_app
from app.schemas.analytics import ChartSpecification, MetricSpec, StructuredQueryPlan
from app.services.ai.adaption_service import AdaptionService, build_safe_dataset_context


class FakeAdaptionService:
    is_configured = True

    def status(self) -> dict[str, Any]:
        return {"configured": True, "provider": "adaption", "model": "mock-model", "message": "ok"}

    def plan_query(
        self,
        question: str,
        context: dict[str, Any],
        history: list[dict[str, Any]] | None = None,
    ) -> tuple[StructuredQueryPlan, dict[str, Any]]:
        if "clarify" in question.lower():
            return StructuredQueryPlan(
                operation="clarify",
                clarification_question="Which metric would you like to compare?",
            ), {"model": "mock-model"}
        if "weather" in question.lower():
            return StructuredQueryPlan(
                operation="unsupported",
                explanation="This dataset does not contain weather information.",
            ), {"model": "mock-model"}
        return StructuredQueryPlan(
            operation="aggregate",
            group_by=["region"],
            metrics=[MetricSpec(column="revenue", aggregation="sum", alias="total_revenue")],
            sort=[{"column": "total_revenue", "direction": "desc"}],  # type: ignore[list-item]
            limit=5,
            recommended_chart=ChartSpecification(
                chart_type="bar",
                title="Revenue by Region",
                x="region",
                y="revenue",
                aggregation="sum",
            ),
        ), {"model": "mock-model"}

    def explain_result(
        self,
        question: str,
        plan: StructuredQueryPlan,
        result_rows: list[dict[str, Any]],
        filtered_rows: int,
        total_rows: int,
    ) -> tuple[str, dict[str, Any]]:
        top = result_rows[0]
        return f"{top['region']} leads with {top['total_revenue']}.", {"model": "mock-model"}

    def generate_chart_spec(self, prompt: str, context: dict[str, Any]) -> tuple[ChartSpecification, dict[str, Any]]:
        return ChartSpecification(
            chart_type="bar",
            title="Revenue by Category",
            x="category",
            y="revenue",
            aggregation="sum",
        ), {"model": "mock-model"}

    def generate_insights(self, evidence: dict[str, Any], context: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        return [
            {
                "title": "Top region identified",
                "explanation": "Computed from real dataset totals.",
                "category": "performance",
                "relevant_columns": ["region", "revenue"],
                "evidence": f"rows={evidence['summary']['total_rows']}",
                "suggested_chart": None,
            }
        ], {"model": "mock-model"}

    def generate_recommendations(self, context: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        return [
            {
                "title": "Revenue by Region",
                "reason": "Compare totals across regions.",
                "spec": {
                    "chart_type": "bar",
                    "title": "Revenue by Region",
                    "x": "region",
                    "y": "revenue",
                    "aggregation": "sum",
                },
            }
        ], {"model": "mock-model"}

    def generate_suggestions(self, context: dict[str, Any]) -> tuple[list[str], dict[str, Any]]:
        return ["Which region leads revenue?"], {"model": "mock-model"}


def test_ai_unconfigured_fails_gracefully(client: TestClient) -> None:
    ds_id = client.post("/api/v1/projects/sample").json()["dataset"]["id"]

    status = client.get("/api/v1/ai/status").json()
    assert status["configured"] is False

    ask = client.post(f"/api/v1/datasets/{ds_id}/ask", json={"question": "Top region?"})
    assert ask.status_code == 503
    assert ask.json()["error"]["code"] == "AI_NOT_CONFIGURED"

    # Baseline insights and suggestions still work without Adaption
    ins = client.post(f"/api/v1/datasets/{ds_id}/ai/insights")
    assert ins.status_code == 200
    assert ins.json()["source"] == "deterministic_baseline"
    assert len(ins.json()["insights"]) >= 1

    sugg = client.post(f"/api/v1/datasets/{ds_id}/ai/suggestions")
    assert sugg.status_code == 200
    assert len(sugg.json()["suggestions"]) >= 3


def test_ask_data_chart_insights_and_followup_mocked(isolated_env) -> None:
    app = create_app()
    app.dependency_overrides[get_adaption_service] = lambda: FakeAdaptionService()
    with TestClient(app) as c:
        ds_id = c.post("/api/v1/projects/sample").json()["dataset"]["id"]

        ask = c.post(f"/api/v1/datasets/{ds_id}/ask", json={"question": "Which region has the most revenue?"})
        assert ask.status_code == 200
        adata = ask.json()
        assert adata["chart"] is not None
        assert len(adata["result"]["rows"]) == 4
        conv_id = adata["conversation_id"]

        # Follow-up clarification
        clar = c.post(f"/api/v1/datasets/{ds_id}/ask", json={"question": "clarify this", "conversation_id": conv_id})
        assert clar.status_code == 200
        assert clar.json()["plan"]["operation"] == "clarify"

        # Unsupported
        unsup = c.post(f"/api/v1/datasets/{ds_id}/ask", json={"question": "What is the weather?"})
        assert unsup.status_code == 200
        assert unsup.json()["plan"]["operation"] == "unsupported"

        # Conversation persistence
        conv = c.get(f"/api/v1/conversations/{conv_id}")
        assert conv.status_code == 200
        assert len(conv.json()["messages"]) == 4

        # Natural-language chart
        chart = c.post(f"/api/v1/datasets/{ds_id}/ai/chart", json={"prompt": "Revenue by category bar chart"})
        assert chart.status_code == 200
        assert len(chart.json()["chart"]["data"]) >= 3

        # Insights cached per version
        ins1 = c.post(f"/api/v1/datasets/{ds_id}/ai/insights")
        assert ins1.status_code == 200
        assert ins1.json()["cached"] is False
        ins2 = c.post(f"/api/v1/datasets/{ds_id}/ai/insights")
        assert ins2.json()["cached"] is True

        # Cleaning invalidates insights cache
        c.post(f"/api/v1/datasets/{ds_id}/clean/apply", json={"operation": "remove_duplicates"})
        ins3 = c.post(f"/api/v1/datasets/{ds_id}/ai/insights")
        assert ins3.json()["cached"] is False


def test_sensitive_columns_redacted_from_ai_context() -> None:
    import pandas as pd

    df = pd.DataFrame([{"customer_email": "alice@example.com", "revenue": 100.0}])
    schema = [
        {"name": "customer_email", "dtype": "text", "unique_count": 1, "missing_count": 0, "sample_values": ["alice@example.com"]},
        {"name": "revenue", "dtype": "float", "unique_count": 1, "missing_count": 0, "sample_values": [100.0]},
    ]
    ctx = build_safe_dataset_context(df, schema, exclude_sensitive=True)
    assert "customer_email" in ctx["redacted_columns"]
    assert ctx["sample_rows"][0]["customer_email"] == "[REDACTED]"


def test_adaption_service_handles_malformed_output() -> None:
    class BadResponse:
        output_text = "not json at all"
        usage = None

    class BadResponses:
        def create(self, **kwargs):
            return BadResponse()

    class BadClient:
        responses = BadResponses()

    svc = AdaptionService(client=BadClient(), model="mock-model")
    try:
        svc.generate_suggestions({"columns": []})
        raise AssertionError("Expected RowhouseError")
    except RowhouseError as exc:
        assert exc.code == "AI_INVALID_RESPONSE"
