"""Optional live Adaption integration tests.

Run manually with:
    RUN_LIVE_ADAPTION_TESTS=1 pytest tests/test_adaption_live.py -v -s
Skipped automatically in CI when no real API key or opt-in flag is provided.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.db.base import Base
from app.db.session import get_engine, reset_db_state
from app.main import create_app

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

LIVE_ENABLED = os.getenv("RUN_LIVE_ADAPTION_TESTS") == "1" and bool(os.getenv("ADAPTION_API_KEY", "").strip())

pytestmark = pytest.mark.skipif(
    not LIVE_ENABLED,
    reason="Set RUN_LIVE_ADAPTION_TESTS=1 with ADAPTION_API_KEY to run live Adaption tests.",
)


def test_live_adaption_full_workflow(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_file = tmp_path / "live_test.db"
    storage_dir = tmp_path / "storage"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("STORAGE_DIR", str(storage_dir))

    get_settings.cache_clear()
    reset_db_state()
    Base.metadata.create_all(bind=get_engine())
    try:
        with TestClient(create_app()) as client:
            status = client.get("/api/v1/ai/status").json()
            assert status["configured"] is True

            sample = client.post("/api/v1/projects/sample")
            assert sample.status_code == 201
            ds_id = sample.json()["dataset"]["id"]

            # 1. Real natural-language question
            q1 = client.post(
                f"/api/v1/datasets/{ds_id}/ask",
                json={"question": "Which region generated the most revenue?"},
            )
            assert q1.status_code == 200, q1.text
            d1 = q1.json()
            assert d1["answer"]
            assert len(d1["result"]["rows"]) >= 1
            print("\nQ1 Answer:", d1["answer"])
            print("Q1 Rows:", d1["result"]["rows"][:4])

            # 2. Contextual follow-up
            q2 = client.post(
                f"/api/v1/datasets/{ds_id}/ask",
                json={
                    "question": "Now show the same breakdown for only the Technology category.",
                    "conversation_id": d1["conversation_id"],
                },
            )
            assert q2.status_code == 200, q2.text
            d2 = q2.json()
            print("Q2 Follow-up Answer:", d2["answer"])
            print("Q2 Follow-up Rows:", d2["result"]["rows"][:4])

            # 3. Natural-language chart generation
            ch = client.post(
                f"/api/v1/datasets/{ds_id}/ai/chart",
                json={"prompt": "Create a bar chart of total profit by category"},
            )
            assert ch.status_code == 200, ch.text
            assert ch.json()["chart"]["data"]
            print("Chart Spec:", ch.json()["spec"])

            # 4. Evidence-backed insights
            ins = client.post(f"/api/v1/datasets/{ds_id}/ai/insights?refresh=true")
            assert ins.status_code == 200, ins.text
            ins_data = ins.json()
            assert ins_data["source"] == "adaption"
            assert len(ins_data["insights"]) >= 1
            print("Insights count:", len(ins_data["insights"]), "First:", ins_data["insights"][0]["title"])

            # 5. Unsupported question handled safely
            unsup = client.post(
                f"/api/v1/datasets/{ds_id}/ask",
                json={"question": "What was the weather in Tokyo yesterday?"},
            )
            assert unsup.status_code == 200, unsup.text
            print("Unsupported op:", unsup.json()["plan"]["operation"], "Answer:", unsup.json()["answer"])
            assert unsup.json()["plan"]["operation"] in ("unsupported", "clarify")
    finally:
        reset_db_state()
        get_settings.cache_clear()
