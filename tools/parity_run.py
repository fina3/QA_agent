import json
import sys
import time

from bugscout.executors.browser import AppServer, BrowserActionExecutor, HttpController, HttpProbe
from bugscout.executors.fast import FastActionExecutor, InProcessApp
from bugscout.executors.parity import parity_scenarios, random_sequences, run_parity
from bugscout.harness import EpisodeRunner
from bugscout.scenarios import InProcessController

n = int(sys.argv[1]); L = int(sys.argv[2])
bug_sets = [(), ("B07",), ("B01", "B15"), ("B09",), ("B06", "B03"), ("B14", "B16"), ("B10", "B11", "B12"), ("B13", "B19", "B20"), ("B17", "B18"), ("B04", "B05", "B08"), ("B02",)]
app = InProcessApp(); fast = EpisodeRunner(InProcessController(app), FastActionExecutor(app), app)
with AppServer() as srv:
    bx = BrowserActionExecutor(srv)
    br = EpisodeRunner(HttpController(srv), bx, HttpProbe(srv))
    t = time.time()
    rep = run_parity(fast, br, parity_scenarios(n, 7, bug_sets), random_sequences(n, L, 11))
    bx.close()
print(json.dumps(rep.to_json(), indent=1, ensure_ascii=False)[:6000]); print("secs", time.time() - t, "ok", rep.ok())
