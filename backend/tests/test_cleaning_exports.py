"""Tests for data cleaning, versioning, undo/restore/reset, and safe CSV exports."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_cleaning_preview_apply_version_undo_reset(client: TestClient) -> None:
    ds = client.post("/api/v1/projects/sample").json()["dataset"]
    ds_id = ds["id"]
    original_rows = ds["row_count"]

    # Preview does NOT mutate dataset
    prev = client.post(
        f"/api/v1/datasets/{ds_id}/clean/preview",
        json={"operation": "remove_duplicates"},
    )
    assert prev.status_code == 200
    assert prev.json()["affected_rows"] >= 20
    assert client.get(f"/api/v1/datasets/{ds_id}").json()["row_count"] == original_rows

    # Apply creates v2
    app_resp = client.post(
        f"/api/v1/datasets/{ds_id}/clean/apply",
        json={"operation": "remove_duplicates"},
    )
    assert app_resp.status_code == 200
    v2 = app_resp.json()["version"]
    assert v2["version_number"] == 2
    assert v2["row_count"] < original_rows

    # Rename column creates v3
    ren = client.post(
        f"/api/v1/datasets/{ds_id}/clean/apply",
        json={
            "operation": "rename_column",
            "columns": ["region"],
            "parameters": {"new_name": "sales_region"},
        },
    )
    assert ren.status_code == 200
    v3 = ren.json()["version"]
    assert v3["version_number"] == 3

    # History & versions
    versions = client.get(f"/api/v1/datasets/{ds_id}/versions").json()
    assert len(versions) == 3
    history = client.get(f"/api/v1/datasets/{ds_id}/clean/history").json()
    assert len(history) == 2

    # Undo back to v2
    undone = client.post(f"/api/v1/datasets/{ds_id}/undo")
    assert undone.status_code == 200
    assert undone.json()["version"]["version_number"] == 2

    # Restore v3
    restored = client.post(f"/api/v1/datasets/{ds_id}/versions/{v3['id']}/restore")
    assert restored.status_code == 200
    assert restored.json()["version"]["version_number"] == 3

    # Reset back to original v1
    reset = client.post(f"/api/v1/datasets/{ds_id}/reset")
    assert reset.status_code == 200
    assert reset.json()["dataset"]["row_count"] == original_rows
    assert reset.json()["version"]["version_number"] == 1


def test_csv_formula_injection_protection_and_exports(client: TestClient) -> None:
    proj = client.post("/api/v1/projects", json={"name": "Export Security"}).json()
    csv_data = b"name,amount\n=cmd|' /C calc'!A0,10\n+SUM(A1:A2),20\nSafe Row,30\n"
    up = client.post(
        f"/api/v1/projects/{proj['id']}/datasets/upload",
        files={"file": ("formula.csv", csv_data, "text/csv")},
    )
    assert up.status_code == 201
    ds_id = up.json()["id"]

    exp = client.post(f"/api/v1/datasets/{ds_id}/export", json={"scope": "current"})
    assert exp.status_code == 200
    assert "'=cmd|" in exp.text
    assert "'+SUM(A1:A2)" in exp.text

    prof_exp = client.post(f"/api/v1/datasets/{ds_id}/export", json={"scope": "profile"})
    assert prof_exp.status_code == 200
    assert "quality_score" in prof_exp.text
