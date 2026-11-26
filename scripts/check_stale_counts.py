"""Clean app (no injected bugs): a single-task status edit leaves the column badges and the activity panel
stale until reload (bug U0, found by the LLM tester; see docs/RESULTS.md section 0c).

usage: python -I scripts/check_stale_counts.py
"""

from __future__ import annotations

from playwright.sync_api import Page, sync_playwright

from bugscout.executors.browser import AppServer, HttpController
from bugscout.scenarios import FixedScenarioSource

STATUSES = ["BACKLOG", "IN_PROGRESS", "BLOCKED", "DONE"]


def snapshot(pg: Page) -> tuple[dict[str, tuple[int, int]], int]:
    """(badge count, cards actually shown) per column, and the number of activity items."""
    cols = {}
    for c in pg.locator("[data-testid=column]").all():
        badge = int(c.locator("[data-testid=column-count]").inner_text())
        cols[c.get_attribute("data-status") or "?"] = (badge, c.locator("[data-testid=task-card]").count())
    return cols, pg.locator("[data-testid=activity-log] li").count()


def main() -> None:
    server = AppServer().start()
    try:
        sc = next(s for s in FixedScenarioSource("validation") if not s.sealed.unseal())  # a clean instance
        HttpController(server).reset(sc)
        with sync_playwright() as p:
            browser = p.chromium.launch()
            pg = browser.new_page()
            pg.goto(server.public_url)
            pg.wait_for_selector("[data-testid=task-card]")
            print("clean scenario", sc.public.scenario_public_id)
            print("before:", snapshot(pg))
            pg.locator("[data-testid=task-open]").first.click()
            sel = pg.locator("[data-testid=task-status-select]")
            cur = sel.input_value()
            nxt = next(s for s in STATUSES if s != cur)
            sel.select_option(nxt)
            pg.locator("[data-testid=submit-task-button]").click()
            pg.wait_for_timeout(800)
            print(f"after {cur}->{nxt}, no reload:", snapshot(pg))
            pg.reload()
            pg.wait_for_selector("[data-testid=task-card]")
            pg.wait_for_timeout(500)
            print("after reload:", snapshot(pg))
            browser.close()
    finally:
        server.stop()


if __name__ == "__main__":
    main()
