"""Tests for projects, CSV/XLSX ingestion, Excel sheet selection, and sample dataset."""

from __future__ import annotations

import io

import openpyxl
from fastapi.testclient import TestClient


def _make_xlsx_bytes() -> bytes:
    wb = openpyxl.Workbook()
    ws1 = wb.active
    ws1.title = "Sales"
    ws1.append(["order_id", "region", "revenue", "order_date"])
    ws1.append([1, "West", 120.5, "2025-01-10"])
    ws1.append([2, "East", 250.0, "2025-02-14"])
    ws2 = wb.create_sheet("EmptySheet")
    ws2.append([])
    ws3 = wb.create_sheet("Summary")
    ws3.append(["metric", "value"])
    ws3.append(["total", 370.5])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_project_crud_search_sort(client: TestClient) -> None:
    r1 = client.post("/api/v1/projects", json={"name": "Alpha", "description": "First project"})
    assert r1.status_code == 201
    p1 = r1.json()
    assert p1["dataset_count"] == 0

    r2 = client.post("/api/v1/projects", json={"name": "Beta", "description": "Revenue analysis"})
    assert r2.status_code == 201

    listed = client.get("/api/v1/projects?sort=name&order=asc").json()
    assert [p["name"] for p in listed] == ["Alpha", "Beta"]

    searched = client.get("/api/v1/projects?search=Revenue").json()
    assert len(searched) == 1
    assert searched[0]["name"] == "Beta"

    updated = client.patch(f"/api/v1/projects/{p1['id']}", json={"name": "Alpha Updated"})
    assert updated.status_code == 200
    assert updated.json()["name"] == "Alpha Updated"

    deleted = client.delete(f"/api/v1/projects/{p1['id']}")
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/projects/{p1['id']}").status_code == 404


def test_csv_preview_import_and_validation(client: TestClient) -> None:
    project = client.post("/api/v1/projects", json={"name": "CSV Project"}).json()

    # Unsupported format
    bad = client.post(
        "/api/v1/datasets/preview",
        files={"file": ("notes.txt", b"hello world", "text/plain")},
    )
    assert bad.status_code == 400
    assert bad.json()["error"]["code"] == "UNSUPPORTED_FILE_TYPE"

    # Empty CSV
    empty = client.post(
        "/api/v1/datasets/preview",
        files={"file": ("empty.csv", b"", "text/csv")},
    )
    assert empty.status_code == 400

    # Valid CSV with duplicate column names and UTF-8 BOM
    csv_bytes = "\ufeffregion,revenue,revenue,city\nWest,100,10,Mumbai\nEast,200,20,Kolkata\n".encode()
    prev = client.post(
        "/api/v1/datasets/preview",
        files={"file": ("test.csv", csv_bytes, "text/csv")},
    )
    assert prev.status_code == 200
    pdata = prev.json()
    assert pdata["row_count"] == 2
    assert pdata["column_count"] == 4
    col_names = [c["name"] for c in pdata["columns_schema"]]
    assert len(set(col_names)) == 4

    imp = client.post(
        "/api/v1/datasets/import",
        json={
            "project_id": project["id"],
            "temp_file_id": pdata["temp_file_id"],
            "name": "Regional Test",
        },
    )
    assert imp.status_code == 201
    ds = imp.json()
    assert ds["row_count"] == 2
    assert ds["active_version_number"] == 1


def test_excel_sheet_selection_and_empty_sheet(client: TestClient) -> None:
    project = client.post("/api/v1/projects", json={"name": "Excel Project"}).json()
    xlsx = _make_xlsx_bytes()

    sheets_resp = client.post(
        "/api/v1/datasets/excel/sheets",
        files={"file": ("report.xlsx", xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert sheets_resp.status_code == 200
    sdata = sheets_resp.json()
    assert "Sales" in sdata["sheets"]
    assert "EmptySheet" in sdata["sheets"]

    # Empty sheet handled gracefully
    empty_prev = client.post(
        f"/api/v1/datasets/excel/preview-sheet?temp_file_id={sdata['temp_file_id']}&selected_sheet=EmptySheet"
    )
    assert empty_prev.status_code == 200
    assert empty_prev.json()["empty_sheet"] is True

    # Valid sheet preview and import
    sales_prev = client.post(
        f"/api/v1/datasets/excel/preview-sheet?temp_file_id={sdata['temp_file_id']}&selected_sheet=Sales"
    )
    assert sales_prev.status_code == 200
    assert sales_prev.json()["row_count"] == 2

    imp = client.post(
        "/api/v1/datasets/import",
        json={
            "project_id": project["id"],
            "temp_file_id": sdata["temp_file_id"],
            "name": "Excel Sales",
            "selected_sheet": "Sales",
        },
    )
    assert imp.status_code == 201
    assert imp.json()["selected_sheet"] == "Sales"


def test_sample_project_and_download(client: TestClient) -> None:
    resp = client.post("/api/v1/projects/sample")
    assert resp.status_code == 201
    data = resp.json()
    assert data["dataset"]["is_sample"] is True
    assert data["dataset"]["row_count"] >= 3000

    prev = client.get("/api/v1/samples/retail_sales/preview")
    assert prev.status_code == 200
    assert prev.json()["synthetic"] is True

    dl = client.get("/api/v1/samples/retail_sales")
    assert dl.status_code == 200
    assert "order_id" in dl.text
