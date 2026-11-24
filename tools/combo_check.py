"""Multi-bug episodes: every verified fingerprint must map to an active bug. Dev diagnostic."""
import collections
import random
import sys

import yaml

from bugscout.rl.env import make_fast_env
from bugscout.scenarios import PublicScenario, Scenario, SealedBugs, TrainScenarioSource

cat = yaml.safe_load(open("configs/bug_catalog.yaml"))["bugs"]
fp2bug = {fp: b for b, m in cat.items() for fp in m["fingerprints"]}
env = make_fast_env(TrainScenarioSource(1))
N = int(sys.argv[1]); pool = sys.argv[2].split(",")
rng = random.Random(42); bad = collections.Counter(); shown = 0
for ep in range(N):
    bugs = tuple(sorted(rng.sample(pool, rng.randint(2, 4))))
    sc = Scenario(PublicScenario("t", f"c-{ep}", rng.randrange(1 << 30), rng.randrange(1 << 30)), SealedBugs(bugs))
    env.reset(options={"scenario": sc}); done = False
    while not done:
        m = env.action_masks(); a = rng.choice([i for i in range(18) if m[i]])
        _, r, t1, t2, info = env.step(a); done = t1 or t2
    for f in env.findings:
        if fp2bug.get(f.fingerprint) not in bugs or f.oracle_status != "verified":
            bad[(bugs, f.fingerprint, f.oracle_status)] += 1
            if shown < int(sys.argv[3] if len(sys.argv) > 3 else 0):
                shown += 1; print(bugs); print(env.render()); print([(x.fingerprint, x.step_index, x.actual) for x in env.findings])
print("episodes", N, "misattributed:", sum(bad.values())); [print(k, v) for k, v in bad.most_common(15)]
