"""Real-browser adapter: Playwright drives Chromium against a TaskFlow server.

Every semantic action is performed through visible UI interactions (click, type, select, key
press, reload, download). Synchronisation uses the app's settle counter (``window.__tf``), never
sleeps. Navigation is restricted to the TaskFlow origin.
"""

from __future__ import annotations

import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import httpx
from playwright.sync_api import Browser, BrowserContext, Page, Playwright, sync_playwright
from playwright.sync_api import Error as PlaywrightError

from bugscout.executors.base import STATUSES, CardView, PublicUIState, StepOutcome
from bugscout.rl.actions import A
from bugscout.scenarios import Scenario

ROOT = Path(__file__).resolve().parents[2]
VIEWPORT = {"width": 1440, "height": 900}
ACTION_TIMEOUT_MS = 8000


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


class AppServer:
    """Launches TaskFlow (public app + token-protected control plane) bound to 127.0.0.1."""

    def __init__(self, port: int | None = None, control_port: int | None = None) -> None:
        self.port = port or free_port()
        self.control_port = control_port or free_port()
        self.token = secrets.token_urlsafe(24)
        self.db_dir = tempfile.mkdtemp(prefix="taskflow-db-")
        self.proc: subprocess.Popen[bytes] | None = None

    @property
    def public_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    @property
    def control_url(self) -> str:
        return f"http://127.0.0.1:{self.control_port}"

    def start(self, timeout_s: float = 30.0) -> AppServer:
        env = dict(os.environ, BUGSCOUT_CONTROL_TOKEN=self.token)
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "app.backend.main", "--port", str(self.port), "--control-port",
             str(self.control_port), "--db-dir", self.db_dir],
            cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        deadline = time.monotonic() + timeout_s
        delay = 0.05
        while time.monotonic() < deadline:
            if self.proc.poll() is not None:
                err = self.proc.stderr.read().decode()[-2000:] if self.proc.stderr else ""
                raise RuntimeError(f"TaskFlow exited during startup: {err}")
            try:
                httpx.get(f"{self.public_url}/healthz", timeout=1).raise_for_status()
                httpx.get(f"{self.control_url}/control/healthz", headers={"X-Control-Token": self.token},
                          timeout=1).raise_for_status()
                return self
            except (httpx.HTTPError, OSError):
                time.sleep(delay)
                delay = min(delay * 2, 0.5)
        raise TimeoutError("TaskFlow did not become ready")

    def stop(self) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None

    def __enter__(self) -> AppServer:
        return self.start()

    def __exit__(self, *exc: object) -> None:
        self.stop()


class HttpController:
    """Trusted controller for a TaskFlow server: installs mutations over the control port."""

    def __init__(self, server: AppServer) -> None:
        self.server = server
        self.client = httpx.Client(timeout=10)

    def reset(self, scenario: Scenario) -> None:
        p = scenario.public
        r = self.client.post(f"{self.server.control_url}/control/reset",
                             json={"scenario_id": p.scenario_public_id, "seed": p.data_seed,
                                   "bug_ids": list(scenario.sealed.unseal())},
                             headers={"X-Control-Token": self.server.token})
        r.raise_for_status()


class HttpProbe:
    """Oracle-only read access: public GET endpoints + token-protected snapshot."""

    def __init__(self, server: AppServer) -> None:
        self.server = server
        self.client = httpx.Client(timeout=10)

    def list_tasks(self, q: str, status: str) -> tuple[list[dict[str, Any]], dict[str, int]]:
        r = self.client.get(f"{self.server.public_url}/api/tasks", params={"project": "web", "q": q, "status": status})
        r.raise_for_status()
        j = r.json()
        return j["tasks"], j["counts"]

    def snapshot(self) -> dict[str, Any]:
        r = self.client.get(f"{self.server.control_url}/control/snapshot", headers={"X-Control-Token": self.server.token})
        r.raise_for_status()
        out: dict[str, Any] = r.json()
        return out


READ_STATE_JS = """
() => {
  const q = (el, sel) => el.querySelector(sel);
  const cards = [], counts = [];
  for (const col of document.querySelectorAll('[data-testid=column]')) {
    counts.push(parseInt(q(col, '[data-testid=column-count]').textContent, 10));
    for (const el of col.querySelectorAll('[data-testid=task-card]')) {
      const due = q(el, '[data-testid=task-due]').textContent;
      cards.push({
        id: parseInt(el.dataset.taskId, 10), status: col.dataset.status,
        title: q(el, '[data-testid=task-title]').textContent,
        priority: q(el, '[data-testid=task-priority]').textContent,
        assignee: q(el, '.assignee-name').textContent,
        due_date: due.startsWith('Due ') ? due.slice(4) : null,
        tags: [...el.querySelectorAll('[data-testid=task-tag]')].map(t => t.textContent),
      });
    }
  }
  const dlg = document.querySelector('[data-testid=task-edit-dialog]');
  const toast = document.querySelector('[data-testid=toast]');
  const search = document.querySelector('[data-testid=active-search]');
  const filter = document.querySelector('[data-testid=status-filter]').dataset.value;
  return {
    cards, counts,
    modal: dlg ? dlg.dataset.kind : null,
    modal_task_id: dlg && dlg.dataset.taskId ? parseInt(dlg.dataset.taskId, 10) : null,
    modal_error: !!document.querySelector('[data-testid=form-error]'),
    search: search ? search.dataset.value : '',
    filter: filter || null,
    toast_kind: toast ? toast.dataset.kind : null,
    can_undo: !document.querySelector('[data-testid=undo-button]').disabled,
  };
}
"""

OVERFLOW_JS = """
() => [...document.querySelectorAll('[data-testid=task-card]')]
  .filter(el => { const t = el.querySelector('[data-testid=task-title]'); return t.scrollWidth > t.clientWidth + 1; })
  .map(el => parseInt(el.dataset.taskId, 10))
"""


class BrowserActionExecutor:
    kind = "browser"

    def __init__(self, server: AppServer, *, headless: bool = True, trace: bool = False,
                 artifact_dir: str | None = None, slow_mo_ms: int = 0, video_dir: str | None = None) -> None:
        self.server = server
        self.headless = headless
        self.trace = trace
        self.artifact_dir = Path(artifact_dir) if artifact_dir else None
        self.slow_mo_ms = slow_mo_ms
        self.video_dir = video_dir
        self._pw: Playwright | None = None
        self._browser: Browser | None = None
        self._ctx: BrowserContext | None = None
        self._page: Page | None = None
        self.browser_version = ""

    # ------------------------------------------------------------------ lifecycle
    def _ensure_browser(self) -> Browser:
        if self._browser is None:
            self._pw = sync_playwright().start()
            self._browser = self._pw.chromium.launch(headless=self.headless, slow_mo=self.slow_mo_ms)
            self.browser_version = self._browser.version
        return self._browser

    @property
    def page(self) -> Page:
        assert self._page is not None
        return self._page

    def _guard(self, route: Any) -> None:
        url = route.request.url
        if url.startswith(self.server.public_url) or url.startswith(("data:", "blob:")):
            route.continue_()
        else:
            route.abort()

    def start_episode(self) -> PublicUIState:
        self.end_episode(None)
        b = self._ensure_browser()
        extra: dict[str, Any] = {"record_video_dir": self.video_dir, "record_video_size": VIEWPORT} if self.video_dir else {}
        self._ctx = b.new_context(viewport=VIEWPORT, accept_downloads=True, **extra)  # type: ignore[arg-type]
        self._ctx.route("**/*", self._guard)
        if self.trace:
            self._ctx.tracing.start(screenshots=True, snapshots=True)
        self._page = self._ctx.new_page()
        self._page.set_default_timeout(ACTION_TIMEOUT_MS)
        self._load(lambda: self.page.goto(self.server.public_url + "/"))
        return self.observe()

    def end_episode(self, trace_path: str | None) -> None:
        if self._ctx is not None:
            if self.trace:
                try:
                    if trace_path:
                        Path(trace_path).parent.mkdir(parents=True, exist_ok=True)
                        self._ctx.tracing.stop(path=trace_path)
                    else:
                        self._ctx.tracing.stop()
                except PlaywrightError:
                    pass
            self._ctx.close()
        self._ctx = None
        self._page = None

    def close(self) -> None:
        self.end_episode(None)
        if self._browser is not None:
            self._browser.close()
        if self._pw is not None:
            self._pw.stop()
        self._browser = None
        self._pw = None

    def screenshot(self, path: str) -> str:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.page.screenshot(path=path)
        return path

    # ------------------------------------------------------------------ sync helpers
    def _rev(self) -> int:
        return int(self.page.evaluate("() => (window.__tf ? window.__tf.rev : 0)"))

    def _settle(self, rev0: int) -> None:
        self.page.wait_for_function("r => window.__tf && window.__tf.pending === 0 && window.__tf.rev > r",
                                    arg=rev0, timeout=ACTION_TIMEOUT_MS)

    def _act(self, fn: Any) -> None:
        rev0 = self._rev()
        fn()
        self._settle(rev0)

    def _load(self, fn: Any) -> None:
        fn()
        self.page.wait_for_function("() => window.__tf && window.__tf.pending === 0 && window.__tf.rev >= 1",
                                    timeout=ACTION_TIMEOUT_MS * 2)

    def _tid(self, testid: str) -> Any:
        return self.page.get_by_test_id(testid)

    def _dialog_open(self) -> bool:
        return bool(self._tid("task-edit-dialog").count())

    def _close_dialog_by_button(self) -> None:
        if self._dialog_open():
            self._act(lambda: self._tid("cancel-button").click())

    def _open_card(self, index: int, task_id: int) -> None:
        card = self._tid("task-card").nth(index)
        got = int(card.get_attribute("data-task-id") or -1)
        if got != task_id:
            raise RuntimeError(f"selector drift: card {index} is TF-{got}, expected TF-{task_id}")
        self._act(lambda: card.get_by_test_id("task-open").click())

    def _fill_form(self, p: dict[str, Any]) -> None:
        self._tid("task-title-input").fill(p["title"])
        self._tid("task-desc-input").fill(p.get("description", ""))
        self._tid("task-assignee-input").fill(p.get("assignee", ""))
        if p.get("due_date"):
            self._tid("task-due-input").fill(p["due_date"])
        self._tid("task-tags-input").fill(", ".join(p.get("tags", [])))

    # ------------------------------------------------------------------ actions
    def execute(self, action: int, params: dict[str, Any]) -> StepOutcome:
        t0 = time.perf_counter()
        out = StepOutcome(valid=True, params=params)
        try:
            self._do(A(action), params, out)
            out.overflow_ids = tuple(self.page.evaluate(OVERFLOW_JS))
        except (PlaywrightError, RuntimeError, OSError) as e:
            out.harness_error = f"{type(e).__name__}: {str(e)[:300]}"
        out.elapsed_ms = (time.perf_counter() - t0) * 1000
        return out

    def _do(self, a: A, p: dict[str, Any], out: StepOutcome) -> None:
        if a == A.OPEN_BOARD:
            self._close_dialog_by_button()
            self._act(lambda: self._tid("nav-board").click())
        elif a == A.OPEN_TASK_FROM_VISIBLE_LIST:
            self._open_card(p["index"], p["task_id"])
        elif a == A.OPEN_NEXT_VISIBLE_TASK:
            self._close_dialog_by_button()
            self._open_card(p["index"], p["task_id"])
        elif a == A.CLOSE_DIALOG:
            self._act(lambda: self.page.keyboard.press("Escape"))
            out.escape_left_open = self._dialog_open()
            if out.escape_left_open:
                self._close_dialog_by_button()
        elif a in (A.CREATE_TASK_VALID, A.CREATE_TASK_EMPTY_TITLE, A.CREATE_TASK_LONG_TITLE):
            self._act(lambda: self._tid("create-task-button").click())
            self._fill_form(p)
            self._act(lambda: self._tid("submit-task-button").click())
        elif a == A.EDIT_TASK_TITLE:
            self._tid("task-title-input").fill(p["title"])
            self._act(lambda: self._tid("submit-task-button").click())
        elif a == A.SET_TASK_STATUS_NEXT:
            self._tid("task-status-select").select_option(p["status"])
            self._act(lambda: self._tid("submit-task-button").click())
        elif a == A.SET_TASK_PRIORITY_HIGH:
            self._tid("task-priority-select").select_option("HIGH")
            self._act(lambda: self._tid("submit-task-button").click())
        elif a == A.DUPLICATE_TASK:
            self._act(lambda: self._tid("duplicate-button").click())
        elif a == A.DELETE_TASK_WITH_CONFIRM:
            self._act(lambda: self._tid("delete-button").click())
            self._act(lambda: self._tid("delete-confirm-button").click())
        elif a == A.UNDO_LAST_DELETE:
            self._act(lambda: self._tid("undo-button").click())
        elif a in (A.SEARCH_CASE_VARIANT, A.SEARCH_WITH_WHITESPACE):
            self._tid("search-input").fill(p["q"])
            self._act(lambda: self._tid("search-button").click())
        elif a == A.APPLY_STATUS_FILTER:
            self._act(lambda: self._tid(f"filter-chip-{p['filter']}").click())
        elif a == A.BULK_UPDATE_TWO_TASKS:
            for tid in p["ids"]:
                box = self.page.locator(f'[data-testid=task-card][data-task-id="{tid}"] [data-testid=task-select]')
                self._act(lambda box=box: box.click())
            # select_option on the already-selected value fires no change event, so do not wait on it
            self._tid("bulk-status-select").select_option(p["status"])
            self._act(lambda: self._tid("bulk-update-button").click())
        elif a == A.RELOAD_AND_INSPECT:
            self._load(lambda: self.page.reload())
            with self.page.expect_download(timeout=ACTION_TIMEOUT_MS) as dl:
                self._act(lambda: self._tid("export-button").click())
            path = dl.value.path()
            out.csv_text = Path(path).read_text(encoding="utf-8") if path else None

    # ------------------------------------------------------------------ observation
    def observe(self) -> PublicUIState:
        s = self.page.evaluate(READ_STATE_JS)
        cards = tuple(CardView(int(c["id"]), c["status"], c["title"], c["priority"], c["assignee"], c["due_date"],
                               tuple(c["tags"])) for c in s["cards"])
        counts = tuple(int(x) for x in s["counts"])
        assert len(counts) == len(STATUSES)
        return PublicUIState(
            cards=cards, counts=(counts[0], counts[1], counts[2], counts[3]), modal=s["modal"],
            modal_task_id=s["modal_task_id"], modal_error=bool(s["modal_error"]), search=s["search"],
            filter=s["filter"], toast_kind=s["toast_kind"], can_undo=bool(s["can_undo"]),
        )
