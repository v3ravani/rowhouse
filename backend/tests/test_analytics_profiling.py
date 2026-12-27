"""Tests for explorer, analytics engine, profiling, dashboard, and chart builder."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _seed_sample_dataset(client: TestClient) -> str:
    return client.post("/api/v1/projects/sample").json()["dataset"]["id"]


def test_explorer_pagination_filter_sort_search(client: TestClient) -> None:
    ds_id = _seed_sample_dataset(client)

    res = client.post(
        f"/api/v1/datasets/{ds_id}/rows/query",
        json={
            "page": 1,
            "page_size": 25,
            "filters": [
                {"column": "region", "operator": "equals", "value": "West"},
                {"column": "revenue", "operator": "gt", "value": 500},
            ],
            "sort": [{"column": "revenue", "direction": "desc"}],
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert len(data["rows"]) <= 25
    assert data["filtered_rows"] < data["total_rows"]
    assert all(r["region"] == "West" and r["revenue"] > 500 for r in data["rows"])
    revenues = [r["revenue"] for r in data["rows"]]
    assert revenues == sorted(revenues, reverse=True)

    # Search
    sr = client.post(
        f"/api/v1/datasets/{ds_id}/rows/query",
        json={"page": 1, "page_size": 10, "search": "Mumbai"},
    )
    assert sr.status_code == 200
    assert sr.json()["filtered_rows"] > 0

    # Invalid column
    bad = client.post(
        f"/api/v1/datasets/{ds_id}/rows/query",
        json={"filters": [{"column": "nonexistent", "operator": "equals", "value": "x"}]},
    )
    assert bad.status_code == 400
    assert bad.json()["error"]["code"] == "INVALID_COLUMN"


def test_aggregation_and_date_grouping(client: TestClient) -> None:
    ds_id = _seed_sample_dataset(client)

    agg = client.post(
        f"/api/v1/datasets/{ds_id}/aggregate",
        json={
            "group_by": ["region"],
            "metrics": [
                {"column": "revenue", "aggregation": "sum", "alias": "total_revenue"},
                {"column": "revenue", "aggregation": "avg", "alias": "avg_revenue"},
                {"column": "order_id", "aggregation": "distinct_count", "alias": "orders"},
            ],
            "sort": [{"column": "total_revenue", "direction": "desc"}],
            "limit": 10,
        },
    )
    assert agg.status_code == 200
    rows = agg.json()["rows"]
    assert len(rows) == 4
    assert rows[0]["total_revenue"] >= rows[1]["total_revenue"]

    monthly = client.post(
        f"/api/v1/datasets/{ds_id}/aggregate",
        json={
            "date_column": "order_date",
            "date_granularity": "month",
            "metrics": [{"column": "revenue", "aggregation": "sum", "alias": "rev"}],
        },
    )
    assert monthly.status_code == 200
    assert len(monthly.json()["rows"]) >= 12


def test_profile_and_dashboard_and_charts(client: TestClient) -> None:
    ds_id = _seed_sample_dataset(client)

    prof = client.get(f"/api/v1/datasets/{ds_id}/profile")
    assert prof.status_code == 200
    pdata = prof.json()
    assert pdata["summary"]["duplicate_row_count"] >= 20
    assert pdata["summary"]["missing_value_count"] > 0
    assert len(pdata["correlations"]["columns"]) >= 3

    dash = client.get(f"/api/v1/datasets/{ds_id}/dashboard")
    assert dash.status_code == 200
    ddata = dash.json()
    assert len(ddata["kpis"]) >= 4
    assert len(ddata["auto_charts"]) >= 3

    # Chart preview: histogram & scatter
    hist = client.post(
        f"/api/v1/datasets/{ds_id}/charts/preview",
        json={"chart_type": "histogram", "title": "Revenue Spread", "x": "revenue", "bins": 10},
    )
    assert hist.status_code == 200
    assert len(hist.json()["data"]) == 10

    bad_hist = client.post(
        f"/api/v1/datasets/{ds_id}/charts/preview",
        json={"chart_type": "histogram", "title": "Bad", "x": "region"},
    )
    assert bad_hist.status_code == 400

    # Save, reopen, duplicate, update, delete chart
    created = client.post(
        f"/api/v1/datasets/{ds_id}/charts",
        json={
            "title": "Revenue by Region",
            "chart_specification": {
                "chart_type": "bar",
                "title": "Revenue by Region",
                "x": "region",
                "y": "revenue",
                "aggregation": "sum",
            },
        },
    )
    assert created.status_code == 201
    chart_id = created.json()["id"]

    fetched = client.get(f"/api/v1/charts/{chart_id}")
    assert fetched.status_code == 200
    assert len(fetched.json()["computed"]["data"]) == 4

    dup = client.post(f"/api/v1/charts/{chart_id}/duplicate")
    assert dup.status_code == 201
    assert "(Copy)" in dup.json()["title"]

    upd = client.patch(f"/api/v1/charts/{chart_id}", json={"title": "Regional Revenue"})
    assert upd.status_code == 200
    assert upd.json()["title"] == "Regional Revenue"

    exp = client.get(f"/api/v1/charts/{chart_id}/export/data")
    assert exp.status_code == 200
    assert "name,value" in exp.text

    assert client.delete(f"/api/v1/charts/{chart_id}").status_code == 204
