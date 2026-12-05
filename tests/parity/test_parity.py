"""Fast vs browser adapter parity on N deterministic action sequences (default 100, see Makefile)."""
import os

import pytest

from bugscout.executors.browser import AppServer, BrowserActionExecutor, HttpController, HttpProbe
from bugscout.executors.fast import FastActionExecutor, InProcessApp
from bugscout.executors.parity import parity_scenarios, random_sequences, run_parity
from bugscout.harness import EpisodeRunner
from bugscout.scenarios import InProcessController

pytestmark = pytest.mark.browser
BUG_SETS = [(), ("B07",), ("B01", "B15"), ("B09",), ("B06", "B03"), ("B14", "B16"), ("B10", "B11", "B12"),
            ("B13", "B19", "B20"), ("B17", "B18"), ("B04", "B05", "B08"), ("B02",),
            ("B29", "B31", "B35"), ("B30", "B33"), ("B32", "B34"),
            ("B37", "B40", "B43"), ("B38", "B42", "B44"), ("B39", "B41"),
            ("B45", "B48", "B52"), ("B46", "B49", "B50"), ("B47", "B51")]


def test_parity_within_tolerance():
    n = int(os.environ.get("PARITY_SEQUENCES", "20"))
    app = InProcessApp()
    fast = EpisodeRunner(InProcessController(app), FastActionExecutor(app), app)
    with AppServer() as srv:
        bx = BrowserActionExecutor(srv)
        try:
            rep = run_parity(fast, EpisodeRunner(HttpController(srv), bx, HttpProbe(srv)),
                             parity_scenarios(n, 7, BUG_SETS), random_sequences(n, 25, 8))
        finally:
            bx.close()
    assert rep.harness_errors == 0, rep.examples
    assert rep.state_mismatches == 0 and rep.obs_mismatches == 0, rep.examples
    assert rep.fingerprint_mismatches_domain == 0, rep.examples
