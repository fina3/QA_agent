import json
import subprocess
import tarfile
import textwrap

import pytest

from bugscout.orchestration.coordinator import Coordinator, OrchestrationConfig, WorkerJob
from bugscout.orchestration.lifecycle import cleanup_owned, ledger_append
from bugscout.orchestration.local import LocalProvider
from bugscout.orchestration.namespace_cli import NamespaceCliProvider
from bugscout.orchestration.provider import check_name, redact
from bugscout.orchestration.results import IntegrityError, merge_worker, verify_and_extract

FAKE_WORKER = textwrap.dedent('''
    import hashlib, json, os, sys, tarfile, time
    job = json.load(open("job/job.json"))
    mode = job.get("mode", "ok")
    if mode == "crash":
        sys.exit(9)
    if mode == "hang":
        time.sleep(30)
    os.makedirs("out", exist_ok=True)
    with open("out/episodes.jsonl", "w") as f:
        for s in job["scenarios"]:
            f.write(json.dumps({"episode_id": "ep-" + s["scenario_public_id"], "scenario_public_id": s["scenario_public_id"],
                                "policy_name": "random", "actions": 35, "root_causes": []}) + "\\n")
    open("out/worker_info.json", "w").write(json.dumps({"ok": True}))
    m = {n: hashlib.sha256(open("out/" + n, "rb").read()).hexdigest() for n in ("episodes.jsonl", "worker_info.json")}
    open("out/bundle_manifest.json", "w").write(json.dumps(m))
    with tarfile.open("out.tgz", "w:gz") as t:
        t.add("out", arcname="out")
    print("BUNDLE " + json.dumps({"path": "out.tgz", "sha256": hashlib.sha256(open("out.tgz", "rb").read()).hexdigest(), "status": 0}))
''')


class FakeCoordinator(Coordinator):
    def setup_command(self):
        return ["{python}", "-c", "print('ready')"]

    def run_command(self):
        return ["{python}", "fake_worker.py"]


def make(tmp_path, faults=None, cfg=None):
    prov = LocalProvider(root=str(tmp_path / "boxes"), faults=faults)
    cfg = cfg or OrchestrationConfig(max_parallel_workers=2, job_retry_limit=1, worker_timeout_s=5, ttl_seconds=600)
    co = FakeCoordinator(prov, cfg, tmp_path / "run", log=lambda s: None, ledger=tmp_path / "ledger.jsonl")
    fake = tmp_path / "fake_worker.py"
    fake.write_text(FAKE_WORKER)
    bundle = tmp_path / "bundle.tgz"
    bundle.write_bytes(b"x")
    return prov, co, {"fake_worker.py": fake}, bundle


def run(co, files, bundle, jobs, doc=None, prov=None):
    doc = doc or {"run_id": "r1"}
    # the fake worker script must sit in the box's /workspaces
    orig = co.p.upload

    def upload(name, local, remote):
        orig(name, local, remote)
        if remote.endswith("fake_worker.py"):
            orig(name, local, "/workspaces/fake_worker.py")
    co.p.upload = upload
    return co.run(jobs, bundle, files, doc, "t1")


def jobs(n=2, per=2):
    return [WorkerJob(f"w{i:02d}", i, [{"scenario_public_id": f"s{i}-{k}"} for k in range(per)]) for i in range(n)]


def test_happy_path_lifecycle_and_cleanup(tmp_path):
    prov, co, files, bundle = make(tmp_path)
    js = run(co, files, bundle, jobs())
    assert [j.state for j in js] == ["COMPLETED", "COMPLETED"]
    states = [r["state"] for r in map(json.loads, (tmp_path / "run" / "workers.jsonl").read_text().splitlines())
              if r["worker_id"] == "w00"]
    assert states == ["PROVISIONING", "READY", "RUNNING", "COLLECTING", "COMPLETED"]
    assert prov.boxes == {} and co.live == {}
    assert len((tmp_path / "run" / "episodes.jsonl").read_text().splitlines()) == 4


def test_transient_create_failure_retries_without_double_counting(tmp_path):
    prov, co, files, bundle = make(tmp_path, faults={"create": 1})
    js = run(co, files, bundle, jobs(1, 3))
    assert js[0].state == "COMPLETED" and js[0].attempt == 1
    assert len((tmp_path / "run" / "episodes.jsonl").read_text().splitlines()) == 3
    assert prov.boxes == {}


def test_worker_crash_and_download_failure_still_expire(tmp_path):
    prov, co, files, bundle = make(tmp_path, faults={"fetch": 5})
    js = run(co, files, bundle, jobs(1))
    assert js[0].state == "FAILED" and prov.boxes == {}
    prov2, co2, files2, bundle2 = make(tmp_path / "b")
    js2 = run(co2, files2, bundle2, jobs(1), doc={"run_id": "r2", "mode": "crash"})
    assert js2[0].state == "FAILED" and prov2.boxes == {}
    expired = [c for c in prov2.calls if c[0] == "expire"]
    assert expired  # every created box was expired


def test_startup_timeout_and_cancellation(tmp_path):
    prov, co, files, bundle = make(tmp_path)
    js = run(co, files, bundle, jobs(1), doc={"run_id": "r3", "mode": "hang"})
    assert js[0].state == "FAILED" and prov.boxes == {}
    prov, co, files, bundle = make(tmp_path / "c")
    co.cancel.set()
    js = co.run(jobs(1), bundle, files, {"run_id": "r4"}, "t1")
    assert js[0].state == "CANCELLED" and prov.boxes == {}


def test_hard_cap_on_live_devboxes(tmp_path):
    cfg = OrchestrationConfig(max_parallel_workers=4, max_workers_hard_limit=1, job_retry_limit=0, worker_timeout_s=5)
    prov, co, files, bundle = make(tmp_path, cfg=cfg)
    co.live["bugscout-other-00-a0"] = 1e18  # pretend one box is already live
    js = run(co, files, bundle, jobs(1))
    assert js[0].state == "FAILED" and "cap" in js[0].error


def test_duplicate_bundle_merge_is_idempotent(tmp_path):
    prov, co, files, bundle = make(tmp_path)
    run(co, files, bundle, jobs(1))
    root = tmp_path / "run" / "workers" / "w00" / "bundle" / "out"
    assert merge_worker(tmp_path / "run", root, "w00") == 0
    assert len((tmp_path / "run" / "episodes.jsonl").read_text().splitlines()) == 2


def test_integrity_check_rejects_tampered_bundle(tmp_path):
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / "a.txt").write_text("hi")
    (tmp_path / "out" / "bundle_manifest.json").write_text(json.dumps({"a.txt": "0" * 64}))
    with tarfile.open(tmp_path / "x.tgz", "w:gz") as t:
        t.add(tmp_path / "out", arcname="out")
    import hashlib
    sha = hashlib.sha256((tmp_path / "x.tgz").read_bytes()).hexdigest()
    with pytest.raises(IntegrityError):
        verify_and_extract(tmp_path / "x.tgz", "f" * 64, tmp_path / "d1")
    with pytest.raises(IntegrityError):
        verify_and_extract(tmp_path / "x.tgz", sha, tmp_path / "d2")


def test_only_owned_devboxes_are_reaped(tmp_path):
    prov = LocalProvider(root=str(tmp_path / "b"))
    for n in ("bugscout-old-00-a0", "bugscout-notmine-00-a0"):
        prov.create(name=n, size="S", ttl_seconds=60)
    prov.boxes["someone-elses-box"] = {"dir": str(tmp_path), "created_at": "2020-01-01T00:00:00+00:00"}
    for b in prov.boxes.values():
        b["created_at"] = "2020-01-01T00:00:00+00:00"
    ledger = tmp_path / "ledger.jsonl"
    ledger_append({"name": "bugscout-old-00-a0", "event": "create"}, ledger)
    assert cleanup_owned("1h", dry_run=True, provider=prov, ledger=ledger) == ["bugscout-old-00-a0"]
    assert "bugscout-old-00-a0" in prov.boxes  # dry run expires nothing
    assert cleanup_owned("1h", dry_run=False, provider=prov, ledger=ledger) == ["bugscout-old-00-a0"]
    assert set(prov.boxes) == {"bugscout-notmine-00-a0", "someone-elses-box"}


def test_namespace_provider_argv_no_shell_and_redaction():
    calls = []

    def fake_run(argv, **kw):
        calls.append((argv, kw))
        return subprocess.CompletedProcess(argv, 0, "[]", "")
    logs = []
    p = NamespaceCliProvider(runner=fake_run, log=logs.append)
    p.create(name="bugscout-abc-00-a0", size="S", ttl_seconds=60)
    p.exec("bugscout-abc-00-a0", ["echo", "$(rm -rf /); token=abc123"], 10)
    p.expire("bugscout-abc-00-a0")
    assert all(kw["shell"] is False for _, kw in calls)
    create = calls[0][0]
    assert create[:2] == ["devbox", "create"] and "--ephemeral" in create and "--size=s" in create
    script = calls[1][0][-1]
    assert calls[1][0][:6] == ["devbox", "exec", "bugscout-abc-00-a0", "--", "bash", "-lc"]
    assert "'$(rm -rf /); token=abc123'" in script  # quoted: never expanded remotely
    assert all("abc123" not in line for line in logs)
    assert calls[-1][0] == ["devbox", "expire", "bugscout-abc-00-a0", "--force"]
    for bad in ("my-devbox", "bugscout-x; rm -rf /", "bugscout-" + "a" * 60, "--force"):
        with pytest.raises(ValueError):
            check_name(bad)
    assert redact("Authorization: Bearer xyz") != "Authorization: Bearer xyz"


def test_live_requires_billing_opt_in(monkeypatch):
    from argparse import Namespace

    from bugscout.orchestration.coordinator import run_devbox_evaluation
    monkeypatch.delenv("ALLOW_NAMESPACE_BILLING", raising=False)
    with pytest.raises(SystemExit):
        run_devbox_evaluation(Namespace(live=True, workers=2, split="validation", episodes=1, policy=["random"],
                                        model=None, run_root="/tmp/x", run_id=None))
    with pytest.raises(SystemExit):
        run_devbox_evaluation(Namespace(live=False, workers=9, split="validation", episodes=1, policy=["random"],
                                        model=None, run_root="/tmp/x", run_id=None))
