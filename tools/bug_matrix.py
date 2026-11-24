"""Per-bug fingerprint matrix under a random-valid policy (fast adapter). Dev diagnostic."""
import collections
import random
import sys

import yaml

from bugscout.rl.env import make_fast_env
from bugscout.scenarios import PublicScenario, Scenario, SealedBugs, TrainScenarioSource

N = int(sys.argv[1]) if len(sys.argv) > 1 else 200
only = sys.argv[2:] or None
cat = yaml.safe_load(open("configs/bug_catalog.yaml"))["bugs"]
env = make_fast_env(TrainScenarioSource(1))
rng = None
shown = collections.Counter()
for b, meta in cat.items():
    if only and b not in only: continue
    rng = random.Random(b+'3'); fps = collections.Counter(); found = 0; unconf = 0
    for ep in range(N):
        sc = Scenario(PublicScenario("t", f"{b}-{ep}", rng.randrange(1 << 30), rng.randrange(1 << 30)), SealedBugs((b,)))
        env.reset(options={"scenario": sc}); done = False
        while not done:
            m = env.action_masks(); a = rng.choice([i for i in range(18) if m[i]])
            _, r, t1, t2, info = env.step(a); done = t1 or t2
        got = {f.fingerprint for f in env.findings if f.oracle_status == "verified"}
        unconf += sum(f.oracle_status != "verified" for f in env.findings)
        for g in got: fps[g] += 1
        found += bool(set(meta["fingerprints"]) & got)
        bad = [f for f in env.findings if f.fingerprint not in meta["fingerprints"]]
        if bad and shown[b] < 1 and "-v" in sys.argv[0:1] + (sys.argv if False else []):
            pass
        if bad and shown[b] < 1 and only:
            shown[b] += 1
            print(env.render()); print([(f.fingerprint, f.step_index, f.expected, f.actual) for f in env.findings])
    extra = {k: v for k, v in fps.items() if k not in meta["fingerprints"]}
    print(b, f"recall_random={found / N:.2f}", "unexpected:", extra, "unconfirmed:", unconf, flush=True)
