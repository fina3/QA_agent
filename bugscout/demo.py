"""Live demo session: one real-browser episode whose every step is published as a frame +
public-state snapshot for the dashboard's "Live worker activity" panel.

Local:   python -m bugscout.demo --policy dqn --model artifacts/models/best.zip
Devbox:  bugscout demo --provider namespace --live   (needs ALLOW_NAMESPACE_BILLING=1)
"""

from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")


def _atomic_write(path: Path, data: bytes) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


def run_session(policy_name: str, model: str | None, split: str, scenario_index: int, live_dir: str,
                step_delay: float, headed: bool, worker: str, record_dir: str | None,
                video_dir: str | None = None) -> dict:
    from bugscout.executors.browser import AppServer, BrowserActionExecutor, HttpController, HttpProbe
    from bugscout.harness import EpisodeRunner
    from bugscout.rl.actions import ACTION_NAMES
    from bugscout.rl.env import BugScoutEnv, EnvConfig
    from bugscout.rl.policies import make_policy
    from bugscout.scenarios import SEALED_SPLITS, ExplicitScenarios, FixedScenarioSource

    live = Path(live_dir)
    live.mkdir(parents=True, exist_ok=True)
    sc = list(FixedScenarioSource(split, allow_sealed=(split in SEALED_SPLITS)))[scenario_index]
    pol = make_policy(policy_name, seed=7, model_path=model)
    session = f"demo-{int(time.time())}"
    out = Path(record_dir or f"artifacts/runs/{session}")
    server = AppServer().start()
    bx = BrowserActionExecutor(server, trace=True, headless=not headed, slow_mo_ms=150 if video_dir else 0,
                               video_dir=video_dir)
    env = BugScoutEnv(EpisodeRunner(HttpController(server), bx, HttpProbe(server)), ExplicitScenarios(),
                      EnvConfig(run_id=session, confirm="deferred", artifact_dir=str(out)))
    reported: list[str] = []

    def publish(step: int, last: str) -> None:
        _atomic_write(live / "frame.png", bx.page.screenshot())
        st = env.runner.state
        view = {"visible": len(st.cards), "columns": list(st.counts), "dialog": st.modal, "search": st.search,
                "filter": st.filter, "toast": st.toast_kind, "can_undo": st.can_undo}
        _atomic_write(live / "state.json", json.dumps({
            "session": session, "worker": worker, "policy": policy_name, "scenario": sc.public.scenario_public_id,
            "step": step, "max_steps": env.config.max_steps, "last_action": last, "public_view": view,
            "verified": reported, "updated_at": time.time()}).encode())

    try:
        obs, _ = env.reset(options={"scenario": sc})
        pol.reset(sc.public.episode_seed)
        publish(0, "(start)")
        done, step = False, 0
        while not done:
            a = pol.act(obs, env.action_masks())
            obs, _, t1, t2, _ = env.step(a)
            step += 1
            reported[:] = [f"{f.fingerprint} (oracle report, confirming at end)" for f in env.findings]
            publish(step, ACTION_NAMES[a])
            done = t1 or t2
            time.sleep(step_delay)
        bx.end_episode(str(out / "traces" / f"{env.episode_id}.zip"))
        findings = env.finalize_episode()
        reported[:] = [f"{f.fingerprint} — {f.oracle_status}" for f in findings]
        st = json.loads((live / "state.json").read_text())
        st.update({"verified": reported, "updated_at": time.time(), "done": True})
        _atomic_write(live / "state.json", json.dumps(st).encode())
        out.mkdir(parents=True, exist_ok=True)
        (out / "demo_findings.json").write_text(json.dumps([f.to_json() for f in findings], indent=1))
        (out / "demo_steps.txt").write_text(env.render())
        return {"session": session, "findings": [f.to_json() for f in findings], "steps": env.render()}
    finally:
        bx.close()
        server.stop()


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--policy", default="dqn")
    ap.add_argument("--model", default="artifacts/models/best.zip")
    ap.add_argument("--split", default="validation")
    ap.add_argument("--scenario-index", type=int, default=0)
    ap.add_argument("--live-dir", default="artifacts/live")
    ap.add_argument("--record-dir", default=None)
    ap.add_argument("--step-delay", type=float, default=0.6)
    ap.add_argument("--headed", action="store_true")
    ap.add_argument("--worker", default="local")
    ap.add_argument("--video-dir", default=None)
    a = ap.parse_args(argv)
    res = run_session(a.policy, a.model if a.policy == "dqn" else None, a.split, a.scenario_index, a.live_dir,
                      a.step_delay, a.headed, a.worker, a.record_dir, a.video_dir)
    print(res["steps"])
    print(json.dumps([(f["fingerprint"], f["oracle_status"]) for f in res["findings"]]))


if __name__ == "__main__":
    main()
