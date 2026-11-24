"""Worker entrypoint, run *inside* a Devbox (or a LocalProvider box).

Reads a job manifest, starts TaskFlow on 127.0.0.1 (random ports, control token generated
here), runs the assigned paired episodes with a real Chromium via Playwright, writes JSONL +
screenshots + traces, and packs them into ``out.tgz`` with a sha256 manifest.
The scenarios' sealed bug lists are consumed by the trusted controller only.
"""

from __future__ import annotations

import argparse
import functools
import hashlib
import json
import os
import sys
import tarfile
import threading
import time
from pathlib import Path

os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _heartbeat(path: Path, stop: threading.Event) -> None:
    while not stop.wait(5):
        path.write_text(json.dumps({"at": time.time()}))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    job = json.loads(Path(a.job).read_text())
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    stop = threading.Event()
    threading.Thread(target=_heartbeat, args=(out / "heartbeat.json", stop), daemon=True).start()

    from bugscout.executors.browser import AppServer, BrowserActionExecutor, HttpController, HttpProbe
    from bugscout.harness import EpisodeRunner
    from bugscout.rl.env import BugScoutEnv, EnvConfig
    from bugscout.rl.eval import evaluate
    from bugscout.rl.policies import make_policy
    from bugscout.scenarios import ExplicitScenarios, PublicScenario, Scenario, SealedBugs
    from bugscout.telemetry.logging import RunWriter, environment_info, utc_now

    model_path = None
    if job.get("model_file"):
        model_path = str(Path(a.job).parent / job["model_file"])
        if _sha(Path(model_path)) != job["model_sha256"]:
            print("FATAL checkpoint hash mismatch", file=sys.stderr)
            return 3
    paths: dict[str, str] = {}
    shas: dict[str, str] = {}
    for pol, m in (job.get("models") or {}).items():
        path = Path(a.job).parent / m["file"]
        if _sha(path) != m["sha256"]:
            print(f"FATAL checkpoint hash mismatch for {pol}", file=sys.stderr)
            return 3
        paths[pol], shas[pol] = str(path), m["sha256"]
    if model_path and "dqn" not in paths:
        paths["dqn"], shas["dqn"] = model_path, job["model_sha256"]
    scenarios = [Scenario(PublicScenario(s["split"], s["scenario_public_id"], s["data_seed"], s["episode_seed"]),
                          SealedBugs(tuple(s["bugs"]))) for s in job["scenarios"]]
    w = RunWriter(out)
    info = {"job_key": job["job_key"], "worker_id": job["worker_id"], "started_at": utc_now(), **environment_info()}
    server = AppServer().start()
    bx = BrowserActionExecutor(server, trace=True)
    status = 0
    try:
        cfg = EnvConfig(run_id=job["run_id"], confirm="deferred", artifact_dir=str(out),
                        wall_clock_cap_s=float(job.get("episode_timeout_s", 120)))
        env = BugScoutEnv(EpisodeRunner(HttpController(server), bx, HttpProbe(server)), ExplicitScenarios(), cfg)
        bx.start_episode()
        info["browser_version"] = bx.browser_version
        mk = {p: functools.partial(make_policy, p, seed=job["baseline_seed"], model_path=paths.get(p)) for p in job["policies"]}
        eps = evaluate(env, mk, scenarios, w, order_seed=job["order_seed"], checkpoint_sha256=shas,
                       trace_dir=out / "traces", progress=lambda s: print(s, flush=True))
        for e in eps:
            e["worker_id"] = job["worker_id"]
        env.close()
    except Exception as e:  # infrastructure failure: report, never count as product findings
        info["error"] = f"{type(e).__name__}: {e}"
        status = 2
    finally:
        server.stop()
        stop.set()
    info["finished_at"] = utc_now()
    (out / "worker_info.json").write_text(json.dumps(info, indent=1))
    files = sorted(p for p in out.rglob("*") if p.is_file() and p.name != "bundle_manifest.json")
    (out / "bundle_manifest.json").write_text(json.dumps({str(p.relative_to(out)): _sha(p) for p in files}, indent=1))
    tgz = out.parent / "out.tgz"
    with tarfile.open(tgz, "w:gz") as t:
        t.add(out, arcname="out")
    (out.parent / "out.tgz.sha256").write_text(_sha(tgz))
    print("BUNDLE", json.dumps({"path": str(tgz), "sha256": _sha(tgz), "status": status}), flush=True)
    return status


if __name__ == "__main__":
    sys.exit(main())
