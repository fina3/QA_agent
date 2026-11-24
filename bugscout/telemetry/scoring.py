"""Trusted post-hoc scoring: maps verified oracle fingerprints to injected bug templates.

Runs in the evaluator after an episode ends; nothing here is visible to policies.
"""

from __future__ import annotations

from typing import Any


def load_scoring_catalog() -> tuple[dict[str, str], dict[str, dict[str, Any]]]:
    """Trusted: fingerprint -> bug template, plus catalog metadata."""
    from app.backend.mutation_engine import load_catalog  # trusted

    cat = load_catalog()
    return {fp: b for b, m in cat.items() for fp in m["fingerprints"]}, cat


def score_episode(executor_kind: str, active: tuple[str, ...], findings: list[dict[str, Any]],
                  fp2bug: dict[str, str], catalog: dict[str, dict[str, Any]]) -> dict[str, Any]:
    verified = sorted({f["fingerprint"] for f in findings if f["oracle_status"] == "verified"})
    root_causes = sorted({fp2bug[fp] for fp in verified if fp2bug.get(fp) in active})
    unmapped = sorted(fp for fp in verified if fp2bug.get(fp) not in active)
    detectable = sorted(b for b in active if executor_kind in catalog[b]["detectable_in"])
    first_step = {}
    for f in findings:
        b = fp2bug.get(f["fingerprint"])
        if f["oracle_status"] == "verified" and b in active and b not in first_step:
            first_step[b] = f["step_index"] + 1
    return {
        "active_bugs": list(active), "detectable_bugs": detectable, "verified_fingerprints": verified,
        "root_causes": root_causes, "unmapped_verified": unmapped,
        "unverified_reports": sum(1 for f in findings if f["oracle_status"] != "verified"),
        "total_reports": len(findings), "actions_to_find": first_step,
    }




def catalog_sha256() -> str:
    import hashlib

    from app.backend.mutation_engine import CATALOG_PATH

    return hashlib.sha256(CATALOG_PATH.read_bytes()).hexdigest()
