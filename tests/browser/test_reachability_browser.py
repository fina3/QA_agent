"""Browser-only templates (B14 layout, B16, B28 and B36 keyboard) plus backend/frontend templates, red/green in
Chromium."""
import pytest
import yaml

from bugscout.executors.browser import BrowserActionExecutor, HttpController, HttpProbe
from bugscout.harness import EpisodeRunner
from bugscout.reachability import find_witness

pytestmark = pytest.mark.browser
CAT = yaml.safe_load(open("configs/bug_catalog.yaml"))["bugs"]


@pytest.mark.parametrize("bug", ["B14", "B16", "B07", "B15", "B28", "B25", "B21", "B36", "B35", "B31", "B30",
                                 "B33", "B37", "B38", "B39", "B40", "B41", "B42", "B43", "B44",
                                 "B45", "B46", "B47", "B48", "B49", "B50", "B51", "B52"])
def test_browser_red_green(server, bug):
    bx = BrowserActionExecutor(server)
    runner = EpisodeRunner(HttpController(server), bx, HttpProbe(server))
    runner.executor.close = lambda: None  # reuse one browser across the witness search
    try:
        w = find_witness(bug, CAT[bug]["fingerprints"], lambda: runner, tries=40)
    finally:
        BrowserActionExecutor.close(bx)
    assert w is not None and w["green_fingerprints"] == []
