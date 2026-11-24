"""Idempotent merge of immutable worker bundles into the coordinator's run directory."""

from __future__ import annotations

import hashlib
import json
import shutil
import tarfile
from pathlib import Path

from bugscout.telemetry.logging import read_jsonl


class IntegrityError(Exception):
    pass


def verify_and_extract(tgz: Path, expected_sha: str, dest: Path) -> Path:
    got = hashlib.sha256(tgz.read_bytes()).hexdigest()
    if got != expected_sha.strip():
        raise IntegrityError(f"bundle sha256 mismatch: {got} != {expected_sha}")
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    with tarfile.open(tgz) as t:
        for m in t.getmembers():
            if m.name.startswith("/") or ".." in Path(m.name).parts or m.issym() or m.islnk():
                raise IntegrityError(f"unsafe member {m.name}")
        t.extractall(dest, filter="data")
    root = dest / "out"
    manifest = json.loads((root / "bundle_manifest.json").read_text())
    for rel, sha in manifest.items():
        if hashlib.sha256((root / rel).read_bytes()).hexdigest() != sha:
            raise IntegrityError(f"file hash mismatch: {rel}")
    return root


def merge_worker(run_dir: Path, worker_root: Path, worker_id: str) -> int:
    """Append a worker's records to the run files, keyed by episode_id: re-merging is a no-op."""
    seen = {e["episode_id"] for e in read_jsonl(run_dir / "episodes.jsonl")}
    added = 0
    new_eps = [e for e in read_jsonl(worker_root / "episodes.jsonl") if e["episode_id"] not in seen]
    new_ids = {e["episode_id"] for e in new_eps}
    rel = worker_root.relative_to(run_dir)
    with open(run_dir / "episodes.jsonl", "a") as fe:
        for e in new_eps:
            e["worker_id"] = worker_id
            fe.write(json.dumps(e, ensure_ascii=False) + "\n")
            added += 1
    for name in ("steps.jsonl", "findings.jsonl"):
        with open(run_dir / name, "a") as fh:
            for r in read_jsonl(worker_root / name):
                if r.get("episode_id") in new_ids:
                    for k in ("screenshot_path", "trace_path"):
                        if r.get(k):
                            r[k] = str(rel / Path(r[k]).relative_to(Path(r[k]).parents[1]))
                    r["worker_id"] = worker_id
                    fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    return added
