"""End-to-end Playwright browser verification suite for Rowhouse.

Runs against the live local frontend (http://127.0.0.1:5173) and backend
(http://127.0.0.1:8000), verifies every core user journey including real
Adaption requests, asserts zero console errors and zero unexpected failed
network requests, checks responsive mobile layout, and captures real screenshots.
"""

from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE_URL = os.getenv("ROWHOUSE_E2E_URL", "http://127.0.0.1:5173")
API_URL = os.getenv("ROWHOUSE_API_URL", "http://127.0.0.1:8000/api/v1")
SCREENSHOT_DIR = Path(__file__).resolve().parents[2] / "docs" / "screenshots"


def _delete_project(project_id: str) -> None:
    req = urllib.request.Request(f"{API_URL}/projects/{project_id}", method="DELETE")
    try:
        with urllib.request.urlopen(req, timeout=10):
            pass
    except Exception:
        pass


def main() -> None:
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    console_errors: list[str] = []
    failed_requests: list[str] = []
    created_project_ids: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()

        page.on(
            "console",
            lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
        )
        page.on(
            "response",
            lambda resp: failed_requests.append(f"{resp.status} {resp.url}")
            if resp.status >= 400 and "/api/" in resp.url
            else None,
        )

        # 1. Open Projects page, verify Welcome Modal, then dismiss it
        page.goto(BASE_URL, wait_until="networkidle")
        page.get_by_role("dialog").wait_for(timeout=10_000)
        assert page.get_by_text("From raw data to clear decisions.").is_visible()
        assert page.get_by_alt_text("Adaption").is_visible()
        page.get_by_role("button", name="Enter Workspace").click()
        page.wait_for_timeout(300)
        assert page.get_by_role("dialog").count() == 0
        assert page.get_by_text("Rowhouse").first.is_visible()
        page.get_by_text("Adaption connected").wait_for(timeout=10_000)

        # 2. One-click sample dataset
        page.get_by_role("button", name="Try sample dataset").first.click()
        page.wait_for_url("**/datasets/*/overview", timeout=20_000)
        page.get_by_text("Total records").wait_for(timeout=15_000)
        page.wait_for_timeout(1200)
        # Track created project ID for cleanup
        dataset_id = page.url.split("/datasets/")[1].split("/")[0]
        with urllib.request.urlopen(f"{API_URL}/datasets/{dataset_id}", timeout=10) as r:
            ds_meta = json.loads(r.read().decode("utf-8"))
            created_project_ids.append(ds_meta["project_id"])

        assert page.locator(".recharts-wrapper svg").count() >= 3, "Expected >= 3 Recharts SVGs on Overview"
        page.screenshot(path=str(SCREENSHOT_DIR / "overview.png"), full_page=True)

        # 3. Apply shared dashboard filter and reset
        page.get_by_role("button", name="Add filter").click()
        page.get_by_label("Filter column 1").select_option("region")
        page.get_by_label("Filter operator 1").select_option("equals")
        page.get_by_label("Filter value 1").fill("West")
        page.get_by_role("button", name="Apply").click()
        page.get_by_text("after filters.").wait_for(timeout=10_000)
        page.get_by_role("button", name="Reset").click()
        page.wait_for_timeout(600)

        # 4. Data Explorer: search, sort, pagination
        page.get_by_role("link", name="Data Explorer").click()
        page.wait_for_url("**/explorer", timeout=10_000)
        page.get_by_role("button", name="Previous").wait_for(timeout=10_000)
        page.get_by_label("Global search").fill("Mumbai")
        page.wait_for_timeout(800)
        page.wait_for_load_state("networkidle")
        assert page.locator("tbody tr").count() > 0
        page.get_by_role("button", name="revenue", exact=True).click()
        page.wait_for_timeout(500)
        page.screenshot(path=str(SCREENSHOT_DIR / "explorer.png"), full_page=False)
        page.get_by_label("Global search").fill("")
        page.wait_for_timeout(500)

        # 5. Data Profile
        page.get_by_role("link", name="Data Profile").click()
        page.wait_for_url("**/profile", timeout=10_000)
        page.get_by_text("Data quality score").wait_for(timeout=15_000)
        page.get_by_text("Numeric correlation matrix").wait_for(timeout=10_000)
        page.wait_for_timeout(800)
        page.screenshot(path=str(SCREENSHOT_DIR / "profile.png"), full_page=False)

        # 6. Chart Builder: switch chart type, preview, save
        page.get_by_role("link", name="Chart Builder").click()
        page.wait_for_url("**/charts", timeout=10_000)
        page.get_by_label("Chart type").select_option("horizontal_bar")
        page.get_by_role("button", name="Update preview").click()
        page.wait_for_timeout(800)
        page.get_by_role("button", name="Save to dashboard").click()
        page.get_by_text("Chart saved to dashboard.").wait_for(timeout=10_000)
        page.screenshot(path=str(SCREENSHOT_DIR / "chart-builder.png"), full_page=False)

        # 7. Ask Data with REAL Adaption call + contextual follow-up
        page.get_by_role("link", name="Ask Data").click()
        page.wait_for_url("**/ask", timeout=10_000)
        page.get_by_label("Ask a question about your dataset").fill("Which region generated the most revenue?")
        page.get_by_role("button", name="Ask Data", exact=True).click()
        page.get_by_text("Rowhouse + Adaption").first.wait_for(timeout=45_000)
        assert page.get_by_text("West").first.is_visible()
        # Follow-up question
        page.get_by_label("Ask a question about your dataset").fill("Now show only the Technology category.")
        page.get_by_role("button", name="Ask Data", exact=True).click()
        page.wait_for_timeout(1000)
        page.wait_for_function(
            "() => (document.body.innerText.match(/ROWHOUSE \\+ ADAPTION/gi) || []).length >= 2",
            timeout=45_000,
        )
        page.wait_for_timeout(800)
        page.screenshot(path=str(SCREENSHOT_DIR / "ask-data.png"), full_page=True)

        # 8. Insights with REAL Adaption
        page.get_by_role("link", name="Insights").click()
        page.wait_for_url("**/insights", timeout=10_000)
        page.get_by_role("button", name="Generate insights").first.click()
        page.get_by_text("Source:").wait_for(timeout=60_000)
        insights_body = page.locator("main").inner_text()
        source_lines = [line for line in insights_body.splitlines() if "Source:" in line]
        print("INSIGHTS SOURCE LINE:", source_lines)
        assert any("adaption" in line.lower() for line in source_lines), (
            f"Expected real Adaption insights source, got: {insights_body[:500]}"
        )
        page.screenshot(path=str(SCREENSHOT_DIR / "insights.png"), full_page=False)

        # 9. Data Cleaning: preview (non-mutating), apply (v2), undo (v1)
        page.get_by_role("link", name="Data Cleaning").click()
        page.wait_for_url("**/cleaning", timeout=10_000)
        page.get_by_role("button", name="Preview change").click()
        page.get_by_text("Not applied yet").wait_for(timeout=10_000)
        page.screenshot(path=str(SCREENSHOT_DIR / "cleaning.png"), full_page=False)
        page.get_by_role("button", name="Apply & create new version").click()
        page.get_by_role("button", name="Apply cleaning").click()
        page.get_by_text("created v2").wait_for(timeout=10_000)
        page.get_by_role("button", name="Undo").click()
        page.get_by_text("restored v1").wait_for(timeout=10_000)

        # 10. Reload Overview and verify persistence
        page.get_by_role("link", name="Overview").click()
        page.wait_for_url("**/overview", timeout=10_000)
        page.reload(wait_until="networkidle")
        page.get_by_text("Saved charts").wait_for(timeout=10_000)

        # 11. Mobile responsive check (390x844)
        page.set_viewport_size({"width": 390, "height": 844})
        page.wait_for_timeout(600)
        overflow = page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth + 2")
        print("MOBILE HORIZONTAL OVERFLOW:", overflow)
        assert not overflow, "Unexpected horizontal overflow on mobile viewport"
        page.screenshot(path=str(SCREENSHOT_DIR / "mobile-overview.png"), full_page=False)
        page.get_by_label("Open navigation").click()
        page.wait_for_timeout(300)
        assert page.get_by_label("Close navigation").last.is_visible()
        page.get_by_label("Close navigation").last.click()
        page.wait_for_timeout(300)

        browser.close()

    for pid in created_project_ids:
        _delete_project(pid)

    print("CONSOLE ERRORS:", console_errors)
    print("FAILED API REQUESTS:", failed_requests)
    assert len(console_errors) == 0, f"Console errors detected: {console_errors}"
    assert len(failed_requests) == 0, f"Failed API requests detected: {failed_requests}"
    print("ALL PLAYWRIGHT E2E JOURNEYS PASSED!")


if __name__ == "__main__":
    main()
