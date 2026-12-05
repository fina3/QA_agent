"""General computer-use browser for LLM workers (the "QA team" study, configs/team_plan.yaml).

Unlike ``BrowserActionExecutor`` (18 semantic TaskFlow actions), a worker here sees what any browser
agent sees and acts on it generically:

  * a screenshot of the viewport,
  * a numbered list of the visible interactive elements (tag, role, label/text, value, state),
  * the visible page text,

and chooses one of: click, type (fill a field, optionally press Enter), select (an <option>),
press (a key, optionally on an element), scroll, reload, wait. Nothing app-specific is exposed: no
data-testids, no task ids, no app state, no bug information.

Every action is recorded with a structural locator (a CSS nth-of-type path from <body>) so that the
same sequence can be replayed on another build of the app with the same data (replay verification).
Synchronisation waits for in-flight app requests to finish (the app's request counter, else network
idle); the agent never sees it.
"""

from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, BrowserContext, Page, Playwright, sync_playwright
from playwright.sync_api import Error as PlaywrightError

from bugscout.executors.browser import AppServer, HttpController
from bugscout.scenarios import Scenario

VIEWPORT = {"width": 1280, "height": 800}
TIMEOUT_MS = 6000
MAX_TEXT = 3500
VERBS = ("click", "type", "select", "press", "scroll", "reload", "wait")

ELEMENTS_JS = r"""
() => {
  const SEL = 'a[href],button,input,select,textarea,summary,[role=button],[role=link],[role=checkbox],[role=tab],' +
              '[role=menuitem],[role=option],[role=switch],[contenteditable=true],[tabindex]:not([tabindex="-1"])';
  const seen = new Set(), out = [];
  const path = el => {
    const parts = [];
    for (let e = el; e && e !== document.body; e = e.parentElement) {
      let i = 1; for (let s = e.previousElementSibling; s; s = s.previousElementSibling) if (s.tagName === e.tagName) i++;
      parts.unshift(e.tagName.toLowerCase() + ':nth-of-type(' + i + ')');
    }
    return 'body > ' + parts.join(' > ');
  };
  const visible = el => {
    const r = el.getBoundingClientRect(), cs = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none' && cs.opacity !== '0';
  };
  const label = el => {
    const t = s => (s || '').replace(/\s+/g, ' ').trim();
    let l = t(el.getAttribute('aria-label'));
    if (!l && el.labels && el.labels.length) l = t(el.labels[0].innerText);
    if (!l) l = t(el.getAttribute('placeholder'));
    if (!l && !['INPUT', 'SELECT', 'TEXTAREA'].includes(el.tagName)) l = t(el.innerText);
    if (!l) l = t(el.getAttribute('title')) || t(el.getAttribute('name'));
    return l.slice(0, 80);
  };
  let cands = [...document.querySelectorAll(SEL)];
  for (const el of document.querySelectorAll('div,span,li,td,label,img,svg')) {
    if (getComputedStyle(el).cursor === 'pointer' && !el.closest(SEL)) cands.push(el);
  }
  for (const el of cands) {
    if (seen.has(el) || !visible(el)) continue;
    seen.add(el);
    const r = el.getBoundingClientRect();
    const d = {tag: el.tagName.toLowerCase(), role: el.getAttribute('role') || '', label: label(el), path: path(el),
               in_view: r.bottom > 0 && r.top < innerHeight, x: Math.round(r.x + r.width / 2), y: Math.round(r.y + r.height / 2)};
    if (el.type) d.type = el.type;
    if ('value' in el && el.tagName !== 'BUTTON' && el.tagName !== 'LI') d.value = String(el.value).slice(0, 80);
    if (el.type === 'checkbox' || el.type === 'radio') d.checked = el.checked;
    if (el.getAttribute('aria-checked')) d.checked = el.getAttribute('aria-checked') === 'true';
    if (el.disabled) d.disabled = true;
    if (el.tagName === 'SELECT') d.options = [...el.options].slice(0, 12).map(o => o.text.trim() + (o.selected ? ' (selected)' : ''));
    out.push(d);
  }
  return out;
}
"""


def control_key(e: dict[str, Any]) -> str:
    """A coarse, data-independent name for a control (coverage / duplicate-work metrics)."""
    lab = re.sub(r"\d+", "#", e.get("label", "")).lower()
    if len(lab) > 30:
        lab = "[long text]"
    return f"{e['tag']}/{e.get('role') or e.get('type') or ''}/{lab}"


class CUBrowser:
    """One isolated TaskFlow instance + one Chromium page, driven by generic actions."""

    def __init__(self, scenario: Scenario, shot_dir: Path) -> None:
        self.scenario, self.shot_dir = scenario, Path(shot_dir)
        self.server: AppServer | None = None
        self._pw: Playwright | None = None
        self._browser: Browser | None = None
        self._ctx: BrowserContext | None = None
        self.page: Page | None = None
        self.elements: list[dict[str, Any]] = []
        self._downloads: list[str] = []

    # ------------------------------------------------------------------ lifecycle
    def start(self, server: AppServer | None = None) -> CUBrowser:
        self.server = server or AppServer().start()
        HttpController(self.server).reset(self.scenario)
        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch(headless=True)
        self._ctx = self._browser.new_context(viewport=VIEWPORT, accept_downloads=True)  # type: ignore[arg-type]
        self._ctx.route("**/*", self._guard)
        self.page = self._ctx.new_page()
        self.page.set_default_timeout(TIMEOUT_MS)
        self.page.on("download", self._on_download)
        self.page.goto(self.server.public_url + "/")
        self._settle()
        return self

    def close(self, stop_server: bool = True) -> None:
        for f in (lambda: self._ctx and self._ctx.close(), lambda: self._browser and self._browser.close(),
                  lambda: self._pw and self._pw.stop()):
            try:
                f()
            except Exception:
                pass
        if stop_server and self.server is not None:
            self.server.stop()

    def _guard(self, route: Any) -> None:
        assert self.server is not None
        url = route.request.url
        if url.startswith(self.server.public_url) or url.startswith(("data:", "blob:")):
            route.continue_()
        else:
            route.abort()

    def _on_download(self, dl: Any) -> None:
        try:
            p = dl.path()
            self._downloads.append(Path(p).read_text(errors="replace") if p else "")
        except Exception:
            self._downloads.append("")

    def _settle(self) -> None:
        assert self.page is not None
        try:
            self.page.wait_for_function("() => !window.__tf || window.__tf.pending === 0", timeout=TIMEOUT_MS)
        except PlaywrightError:
            pass
        try:
            self.page.wait_for_load_state("networkidle", timeout=2000)
        except PlaywrightError:
            pass
        self.page.wait_for_timeout(120)

    # ------------------------------------------------------------------ observation
    def observe(self, shot_path: Path | None = None) -> dict[str, Any]:
        assert self.page is not None
        self.elements = self.page.evaluate(ELEMENTS_JS)
        try:
            text = self.page.inner_text("body")
        except PlaywrightError:
            text = ""
        text = re.sub(r"\n{3,}", "\n\n", text).strip()
        if shot_path is not None:
            shot_path.parent.mkdir(parents=True, exist_ok=True)
            self.page.screenshot(path=str(shot_path))
        return {"elements": self.elements, "text": text[:MAX_TEXT], "text_truncated": len(text) > MAX_TEXT,
                "url_path": re.sub(r"^https?://[^/]+", "", self.page.url)}

    @staticmethod
    def render_elements(elements: list[dict[str, Any]]) -> str:
        lines = []
        for i, e in enumerate(elements, 1):
            bits = [e["tag"] + (f"[{e['type']}]" if e.get("type") and e["tag"] == "input" else ""),
                    f"role={e['role']}" if e.get("role") else "", repr(e.get("label", ""))]
            if "value" in e and e["value"] != "":
                bits.append(f"value={e['value']!r}")
            if "checked" in e:
                bits.append("checked" if e["checked"] else "unchecked")
            if e.get("disabled"):
                bits.append("disabled")
            if e.get("options"):
                bits.append("options=" + " | ".join(e["options"]))
            if not e.get("in_view", True):
                bits.append("(below/above the fold)")
            lines.append(f"[{i}] " + " ".join(b for b in bits if b))
        return "\n".join(lines) or "(no interactive elements)"

    # ------------------------------------------------------------------ actions
    def act(self, action: dict[str, Any]) -> dict[str, Any]:
        """Perform one generic action chosen against the CURRENT element list (``ref`` is 1-based).
        Returns {"ok", "error", "csv", "record"}; ``record`` is the replayable form."""
        verb = str(action.get("action", "")).lower()
        if not verb and str(action.get("type", "")).lower() in VERBS:  # {"type": "click", "ref": 3}
            verb = str(action["type"]).lower()
        rec: dict[str, Any] = {"action": verb}
        el = None
        if "ref" in action and action["ref"] not in (None, ""):
            try:
                el = self.elements[int(action["ref"]) - 1]
            except (ValueError, IndexError, TypeError):
                return {"ok": False, "error": f"no element [{action.get('ref')}]", "csv": None, "record": rec}
            rec.update(path=el["path"], label=el.get("label", ""), tag=el["tag"], control=control_key(el))
        for k in ("text", "option", "key", "dy", "submit"):
            if k in action:
                rec[k] = action[k]
        res = self.perform(rec)
        res["record"] = rec
        return res

    def perform(self, rec: dict[str, Any]) -> dict[str, Any]:
        """Execute a recorded action (also used for replay on another build)."""
        assert self.page is not None
        page, verb, n_dl = self.page, rec["action"], len(self._downloads)
        loc = page.locator(rec["path"]).first if rec.get("path") else None
        err = None
        try:
            if verb not in VERBS:
                raise ValueError(f"unknown action {verb!r}; use one of {', '.join(VERBS)}")
            if verb in ("click", "type", "select") and loc is None:
                raise ValueError(f"{verb} needs a ref")
            if verb == "click":
                assert loc is not None
                loc.click()
            elif verb == "type":
                assert loc is not None
                loc.fill(str(rec.get("text", "")))
                if rec.get("submit"):
                    loc.press("Enter")
            elif verb == "select":
                assert loc is not None
                opt = re.sub(r"\s*\(selected\)$", "", str(rec.get("option", "")))
                loc.select_option(label=opt)
            elif verb == "press":
                key = str(rec.get("key", "Escape"))
                (loc.press(key) if loc is not None else page.keyboard.press(key))
            elif verb == "scroll":
                page.mouse.wheel(0, int(rec.get("dy", 600)))
            elif verb == "reload":
                page.reload()
            elif verb == "wait":
                page.wait_for_timeout(800)
        except (PlaywrightError, ValueError, TypeError) as e:
            err = str(e).splitlines()[0][:200]
        self._settle()
        t_end = time.monotonic() + 1.5
        while verb == "click" and len(self._downloads) == n_dl and time.monotonic() < t_end and err is None \
                and rec.get("label", "").lower().find("export") >= 0:
            page.wait_for_timeout(100)  # a download may still be arriving
        csv = self._downloads[-1] if len(self._downloads) > n_dl else None
        return {"ok": err is None, "error": err, "csv": csv}
