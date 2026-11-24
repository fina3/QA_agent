"""Multi-Devbox browser evaluation coordinator.

Lifecycle per worker: PENDING -> PROVISIONING -> READY -> RUNNING -> COLLECTING -> COMPLETED
(or FAILED / CANCELLED). Every created Devbox is expired in a ``finally`` block, on SIGINT/SIGTERM,
and at interpreter exit; a TTL watchdog expires any box that outlives its deadline. Without
``--live`` *and* ``ALLOW_NAMESPACE_BILLING=1`` the run is a dry run on ``LocalProvider``.
"""

from __future__ import annotations

import atexit
import datetime as dt
import json
import os
import shutil
import signal
import subprocess
import tempfile
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from bugscout.telemetry.logging import RunWriter, environment_info, git_sha, new_run_id, sha256_file, utc_now

from .lifecycle import ledger_append
from .provider import DevboxProvider, ProviderError, check_name
from .results import merge_worker, verify_and_extract

ROOT = Path(__file__).resolve().parents[2]
STATES = ("PENDING", "PROVISIONING", "READY", "RUNNING", "COLLECTING", "COMPLETED", "FAILED", "CANCELLED")


@dataclass
class OrchestrationConfig:
    max_parallel_workers: int = 2
    max_workers_hard_limit: int = 4
    size: str = "S"
    ttl_seconds: int = 3600
    worker_timeout_s: int = 1200
    run_timeout_s: int = 3600
    job_retry_limit: int = 1
    image: str = "builtin:default"
    idle_stop: str = "30m"

    @classmethod
    def load(cls, path: Path = ROOT / "configs" / "devbox.yaml") -> OrchestrationConfig:
        n = yaml.safe_load(path.read_text())["namespace"]
        return cls(n["max_parallel_workers"], n["max_workers_hard_limit"], n["initial_size"], n["ttl_seconds"],
                   n["worker_timeout_s"], n["run_timeout_s"], n["job_retry_limit"], n.get("image", "builtin:default"),
                   n.get("auto_stop_idle_timeout", "30m"))


@dataclass
class WorkerJob:
    worker_id: str
    index: int
    scenarios: list[dict[str, Any]]
    attempt: int = 0
    state: str = "PENDING"
    devbox: str | None = None
    created_at: float | None = None
    expired_at: float | None = None
    episodes: int = 0
    error: str | None = None
    history: list[dict[str, Any]] = field(default_factory=list)


class Coordinator:
    def __init__(self, provider: DevboxProvider, cfg: OrchestrationConfig, run_dir: Path, *,
                 log: Callable[[str], None] = print, ledger: Path | None = None) -> None:
        self.p, self.cfg, self.run_dir, self.log = provider, cfg, run_dir, log
        self.w = RunWriter(run_dir)
        self.live: dict[str, float] = {}      # devbox name -> TTL deadline (monotonic)
        self.lock = threading.Lock()
        self.cancel = threading.Event()
        self.ledger = ledger
        self._installed = False

    # ---------------------------------------------------------------- bookkeeping
    def _state(self, job: WorkerJob, state: str, detail: str = "") -> None:
        assert state in STATES
        job.state = state
        rec = {"worker_id": job.worker_id, "attempt": job.attempt, "state": state, "devbox": job.devbox,
               "at": utc_now(), "detail": detail[:500]}
        job.history.append(rec)
        self.w.append("workers.jsonl", rec)
        self.log(f"[{job.worker_id}#{job.attempt}] {state} {detail[:160]}")

    def _ledger(self, rec: dict[str, Any]) -> None:
        if self.ledger is None:
            ledger_append(rec)
        else:
            ledger_append(rec, self.ledger)

    def _expire(self, name: str) -> None:
        with self.lock:
            if name not in self.live:
                return
            self.live.pop(name)
        for i in range(3):
            try:
                self.p.expire(name)
                self._ledger({"name": name, "event": "expired"})
                self.log(f"expired {name}")
                return
            except ProviderError as e:
                self.log(f"expire {name} failed ({e}); retry {i + 1}/3")
                time.sleep(2 * (i + 1))
        self._ledger({"name": name, "event": "expire_failed"})
        self.log(f"!!! could not expire {name}; run `bugscout devboxes cleanup-owned --older-than 0m --yes`")

    def expire_all(self) -> None:
        for name in list(self.live):
            self._expire(name)

    def _install_handlers(self) -> None:
        if self._installed or threading.current_thread() is not threading.main_thread():
            return
        self._installed = True

        def handler(signum: int, _frame: Any) -> None:
            self.log(f"signal {signum}: cancelling and expiring all owned devboxes")
            self.cancel.set()
            self.expire_all()
            raise KeyboardInterrupt

        signal.signal(signal.SIGINT, handler)
        signal.signal(signal.SIGTERM, handler)
        atexit.register(self.expire_all)

    def _watchdog(self) -> None:
        while not self.cancel.is_set():
            now = time.monotonic()
            for name, deadline in list(self.live.items()):
                if now > deadline:
                    self.log(f"TTL exceeded for {name}; expiring")
                    self._expire(name)
            self.cancel.wait(5)

    # ---------------------------------------------------------------- one worker
    def _check_cancel(self, job: WorkerJob) -> None:
        if self.cancel.is_set():
            raise InterruptedError("cancelled")

    def run_worker(self, job: WorkerJob, bundle: Path, job_files: dict[str, Path], job_doc: dict[str, Any],
                   run_tag: str) -> None:
        while True:
            name = check_name(f"bugscout-{run_tag}-{job.index:02d}-a{job.attempt}")
            job.devbox = name
            try:
                self._check_cancel(job)
                self._state(job, "PROVISIONING")
                with self.lock:
                    if len(self.live) >= self.cfg.max_workers_hard_limit:
                        raise ProviderError("hard live-devbox cap reached", transient=False)
                    self.live[name] = time.monotonic() + self.cfg.ttl_seconds
                self._ledger({"name": name, "event": "create", "run_dir": str(self.run_dir),
                              "ttl_seconds": self.cfg.ttl_seconds})
                job.created_at = time.time()
                try:
                    self.p.create(name=name, size=self.cfg.size, ttl_seconds=self.cfg.ttl_seconds)
                except Exception:
                    with self.lock:
                        self.live.pop(name, None)
                    raise
                self.p.wait_ready(name, 180)
                self._check_cancel(job)
                self.p.upload(name, str(bundle), "/workspaces/bundle.tgz")
                doc = dict(job_doc, worker_id=job.worker_id, job_key=f"{job_doc['run_id']}/{job.worker_id}/{job.attempt}",
                           scenarios=job.scenarios)
                jpath = Path(tempfile.mkdtemp()) / "job.json"
                jpath.write_text(json.dumps(doc))
                self.p.upload(name, str(jpath), "/workspaces/job/job.json")
                for rel, local in job_files.items():
                    self.p.upload(name, str(local), f"/workspaces/job/{rel}")
                res = self.p.exec(name, self.setup_command(), 900)
                if res.returncode != 0:
                    raise ProviderError(f"bootstrap failed: {res.stderr[-400:] or res.stdout[-400:]}")
                self._state(job, "READY", res.stdout.strip().splitlines()[-1] if res.stdout.strip() else "")
                self._check_cancel(job)
                self._state(job, "RUNNING")
                remaining = max(60, int(self.live.get(name, time.monotonic() + 60) - time.monotonic()))
                res = self.p.exec(name, self.run_command(), min(self.cfg.worker_timeout_s, remaining))
                bundle_line = next((ln for ln in res.stdout.splitlines() if ln.startswith("BUNDLE ")), None)
                if bundle_line is None:
                    raise ProviderError(f"worker produced no bundle rc={res.returncode}: {res.stderr[-400:]}")
                meta = json.loads(bundle_line[7:])
                self._state(job, "COLLECTING", f"worker status={meta['status']}")
                wdir = self.run_dir / "workers" / job.worker_id
                wdir.mkdir(parents=True, exist_ok=True)
                self.p.fetch_artifacts(name, "/workspaces/out.tgz", str(wdir / "out.tgz"))
                root = verify_and_extract(wdir / "out.tgz", meta["sha256"], wdir / "bundle")
                job.episodes = merge_worker(self.run_dir, root, job.worker_id)
                if meta["status"] != 0:
                    info = json.loads((root / "worker_info.json").read_text())
                    raise ProviderError(f"worker error: {info.get('error')}", transient=False)
                self._state(job, "COMPLETED", f"{job.episodes} episodes merged")
                return
            except (InterruptedError, KeyboardInterrupt):
                self._state(job, "CANCELLED")
                return
            except Exception as e:
                job.error = f"{type(e).__name__}: {e}"
                transient = isinstance(e, ProviderError) and e.transient
                retry = transient and job.attempt < self.cfg.job_retry_limit and job.episodes == 0
                self._state(job, "FAILED", job.error + (" (will retry)" if retry else ""))
                if not retry:
                    return
                job.attempt += 1   # a retry is the same job, never extra evaluation episodes
            finally:
                self._expire(name)
                job.expired_at = time.time()

    def setup_command(self) -> list[str]:
        if self.p.kind == "local":
            return ["{python}", "-c", "import tarfile,os; os.makedirs('bugscout',exist_ok=True); "
                    "tarfile.open('bundle.tgz').extractall('bugscout', filter='data'); print('local worker ready')"]
        return ["bash", "-c", "set -e; mkdir -p /workspaces/bugscout && cd /workspaces/bugscout && "
                "tar xzf ../bundle.tgz && bash scripts/bootstrap_worker.sh | tail -1"]

    def run_command(self) -> list[str]:
        if self.p.kind == "local":
            return ["{python}", "-m", "bugscout.orchestration.worker", "--job", "/workspaces/job/job.json",
                    "--out", "/workspaces/out"]
        return ["bash", "-c", "cd /workspaces/bugscout && .venv/bin/python -m bugscout.orchestration.worker "
                "--job /workspaces/job/job.json --out /workspaces/out"]

    # ---------------------------------------------------------------- whole run
    def run(self, jobs: list[WorkerJob], bundle: Path, job_files: dict[str, Path], job_doc: dict[str, Any],
            run_tag: str) -> list[WorkerJob]:
        self._install_handlers()
        threading.Thread(target=self._watchdog, daemon=True).start()
        n = min(len(jobs), self.cfg.max_parallel_workers, self.cfg.max_workers_hard_limit)
        deadline = time.monotonic() + self.cfg.run_timeout_s
        try:
            with ThreadPoolExecutor(max_workers=n) as pool:
                futs = [pool.submit(self.run_worker, j, bundle, job_files, job_doc, run_tag) for j in jobs]
                for f in futs:
                    f.result(timeout=max(1, deadline - time.monotonic()))
        finally:
            self.cancel.set()
            self.expire_all()
        return jobs


def make_bundle(dest: Path) -> Path:
    """Version-pinned code bundle: ``git archive HEAD`` (the recorded git SHA)."""
    subprocess.run(["git", "archive", "--format=tar.gz", "-o", str(dest), "HEAD"], cwd=ROOT, check=True)
    return dest


def split_round_robin(items: list[Any], n: int) -> list[list[Any]]:
    return [items[i::n] for i in range(n)]


def run_devbox_evaluation(a: Any) -> Path:
    from bugscout.cli import _scenarios, strata_for
    from bugscout.scenarios import manifest_sha256
    from bugscout.telemetry.report import build_report

    from .local import LocalProvider
    from .namespace_cli import NamespaceCliProvider

    cfg = OrchestrationConfig.load()
    ecfg = yaml.safe_load((ROOT / "configs" / "eval.yaml").read_text())["evaluation"]
    live = bool(a.live) and os.environ.get("ALLOW_NAMESPACE_BILLING") == "1"
    if a.live and not live:
        raise SystemExit("--live requires ALLOW_NAMESPACE_BILLING=1 in the environment")
    if a.workers > cfg.max_workers_hard_limit:
        raise SystemExit(f"--workers {a.workers} exceeds the hard limit {cfg.max_workers_hard_limit}")
    cfg.max_parallel_workers = min(a.workers, cfg.max_workers_hard_limit)
    if live:
        provider: DevboxProvider = NamespaceCliProvider(image=cfg.image, idle_stop=cfg.idle_stop)
        if not NamespaceCliProvider.available() or not provider.auth_ok():  # type: ignore[attr-defined]
            raise SystemExit("devbox CLI missing or not authenticated (run `devbox login`)")
    else:
        provider = LocalProvider()
        print("DRY RUN: no Namespace Devboxes will be created (use --live with ALLOW_NAMESPACE_BILLING=1). "
              "Workers run locally through LocalProvider.")
    policies = a.policy or ecfg["policies"]
    run_id = a.run_id or new_run_id(f"devbox-{a.split}-{'live' if live else 'dry'}")
    run_dir = Path(a.run_root) / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    scenarios = _scenarios(a.split, a.episodes)
    sc_docs = [{"split": s.public.split, "scenario_public_id": s.public.scenario_public_id,
                "data_seed": s.public.data_seed, "episode_seed": s.public.episode_seed,
                "bugs": list(s.sealed.unseal())} for s in scenarios]
    n = min(a.workers, len(sc_docs))
    jobs = [WorkerJob(f"w{i:02d}", i, part) for i, part in enumerate(split_round_robin(sc_docs, n))]
    tmp = Path(tempfile.mkdtemp(prefix="bugscout-bundle-"))
    bundle = make_bundle(tmp / "bundle.tgz")
    job_files: dict[str, Path] = {}
    model_sha = None
    if a.model:
        job_files["model.zip"] = Path(a.model)
        model_sha = sha256_file(a.model)
    models: dict[str, dict[str, str]] = {}
    if a.model:
        models["dqn"] = {"file": "model.zip", "sha256": str(model_sha)}
    for pol, attr in (("ppo", "ppo_model"), ("rppo", "rppo_model")):
        path = getattr(a, attr, None)
        if path and pol in policies:
            job_files[f"model_{pol}.zip"] = Path(path)
            models[pol] = {"file": f"model_{pol}.zip", "sha256": sha256_file(path)}
    job_doc = {"run_id": run_id, "policies": policies, "model_file": "model.zip" if a.model else None,
               "model_sha256": model_sha, "models": models, "order_seed": ecfg["order_seed"], "baseline_seed": ecfg["baseline_seed"],
               "episode_timeout_s": 120}
    manifest = {"run_id": run_id, "kind": "devbox-evaluation", "started_at": utc_now(), "live": live,
                "provider": provider.kind, "split": a.split, "split_manifest_sha256": manifest_sha256(a.split),
                "executor": "browser", "policies": policies, "episodes_per_policy": len(sc_docs), "workers": n,
                "checkpoint": a.model, "checkpoint_sha256": model_sha,
                "checkpoint_sha256s": {k: v["sha256"] for k, v in models.items()}, "bundle_sha256": sha256_file(bundle),
                "git_sha": git_sha(), "bug_catalog_sha256": sha256_file(ROOT / "configs" / "bug_catalog.yaml"),
                "order_seed": ecfg["order_seed"], "baseline_seed": ecfg["baseline_seed"],
                "max_actions": 35, "bootstrap_resamples": ecfg["bootstrap_resamples"],
                "strata": strata_for(a.split), "devbox": cfg.__dict__,
                "coordinator_env": environment_info()}
    RunWriter(run_dir).write_json("manifest.json", manifest)
    co = Coordinator(provider, cfg, run_dir)
    t0 = time.time()
    try:
        co.run(jobs, bundle, job_files, job_doc, run_id.split("_")[-1][:6])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    minutes = sum(((j.expired_at or time.time()) - j.created_at) / 60 for j in jobs if j.created_at)
    winfo: list[dict[str, Any]] = []
    for j in jobs:
        p = run_dir / "workers" / j.worker_id / "bundle" / "out" / "worker_info.json"
        winfo.append({"worker_id": j.worker_id, "state": j.state, "attempts": j.attempt + 1, "devbox": j.devbox,
                      "episodes_merged": j.episodes, "error": j.error,
                      "env": json.loads(p.read_text()) if p.exists() else None})
    manifest.update({"finished_at": utc_now(), "wall_clock_s": round(time.time() - t0, 1),
                     "devbox_minutes": round(minutes, 2), "workers_detail": winfo,
                     "browser_version": next((w["env"] or {}).get("browser_version") for w in winfo if w["env"])
                     if any(w["env"] for w in winfo) else None})
    RunWriter(run_dir).write_json("manifest.json", manifest)
    if (run_dir / "episodes.jsonl").exists():
        build_report(run_dir)
        print((run_dir / "REPORT.md").read_text()[:3000])
    states = {j.worker_id: j.state for j in jobs}
    print(f"workers: {states}; devbox-minutes={manifest['devbox_minutes']}; live boxes left={list(co.live)}")
    print(f"run dir: {run_dir}")
    _ = dt
    return run_dir


def run_devbox_demo(a: Any) -> None:
    """One live real-browser episode on a fresh Devbox; frames are pulled every ~2 s into
    artifacts/live for the dashboard. The box is expired in ``finally``."""
    from .namespace_cli import NamespaceCliProvider

    if not (a.live and os.environ.get("ALLOW_NAMESPACE_BILLING") == "1"):
        raise SystemExit("devbox demo needs --live and ALLOW_NAMESPACE_BILLING=1 (use --provider local otherwise)")
    cfg = OrchestrationConfig.load()
    prov = NamespaceCliProvider(image=cfg.image, idle_stop=cfg.idle_stop)
    tag = os.urandom(3).hex()
    name = check_name(f"bugscout-demo-{tag}")
    tmp = Path(tempfile.mkdtemp(prefix="bugscout-demo-"))
    bundle = make_bundle(tmp / "bundle.tgz")
    live_dir = Path(a.live_dir)
    live_dir.mkdir(parents=True, exist_ok=True)
    co = Coordinator(prov, cfg, Path(a.run_root) / f"demo-devbox-{tag}")
    co._install_handlers()
    co.live[name] = time.monotonic() + cfg.ttl_seconds
    ledger_append({"name": name, "event": "create", "purpose": "live demo"})
    try:
        prov.create(name=name, size=cfg.size, ttl_seconds=cfg.ttl_seconds)
        prov.wait_ready(name, 180)
        prov.upload(name, str(bundle), "/workspaces/bundle.tgz")
        if a.model:
            prov.upload(name, a.model, "/workspaces/bugscout_model.zip")
        print("bootstrapping worker (CPU torch + Chromium)…", flush=True)
        res = prov.exec(name, co.setup_command(), 900)
        if res.returncode != 0:
            raise ProviderError("bootstrap failed: " + res.stderr[-300:])
        cmd = ("cd /workspaces/bugscout && nohup .venv/bin/python -m bugscout.demo "
               f"--policy {a.policy} --model /workspaces/bugscout_model.zip --split {a.split} "
               f"--scenario-index {a.scenario_index} --live-dir /workspaces/live --record-dir /workspaces/demo_run "
               f"--step-delay {a.step_delay} --worker {name} > /workspaces/demo.log 2>&1 &")
        prov.exec(name, ["bash", "-c", cmd], 60)
        print(f"live episode running on {name}; streaming frames to {live_dir} (open the dashboard)", flush=True)
        deadline = time.monotonic() + 900
        while time.monotonic() < deadline:
            try:
                prov.fetch_artifacts(name, "/workspaces/live", str(live_dir))
                st = json.loads((live_dir / "state.json").read_text())
                print(f"  step {st['step']}/{st['max_steps']} {st['last_action']}", flush=True)
                if st.get("done"):
                    break
            except (ProviderError, FileNotFoundError, json.JSONDecodeError):
                pass
            time.sleep(2)
        rec = Path(a.run_root) / f"demo-devbox-{tag}"
        prov.fetch_artifacts(name, "/workspaces/demo_run", str(rec))
        prov.fetch_artifacts(name, "/workspaces/demo.log", str(rec / "demo.log"))
        print((rec / "demo.log").read_text()[-2500:])
        print(f"recorded evidence: {rec}")
    finally:
        co.expire_all()
        shutil.rmtree(tmp, ignore_errors=True)
