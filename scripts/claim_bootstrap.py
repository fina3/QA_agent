"""Paired bootstrap over scenarios of claim precision / claim recall between two claim_judge outputs
of the same run (e.g. raw claims vs replay-verified claims). Pooled ratios per resample.

usage: python scripts/claim_bootstrap.py RUN_DIR/claim_judgement.json RUN_DIR/claim_judgement_diff.json
"""

from __future__ import annotations

import json
import random
import sys


def per_scenario(path: str) -> dict[str, tuple[int, int, int, int]]:
    """scenario -> (supported, distinct claims, injected bugs named, injected bugs)."""
    eps = json.loads(open(path).read())["episodes"]
    out = {}
    for sid, v in eps.items():
        cl = v["judgement"].get("claims", [])
        sup = [c for c in cl if c.get("label") == "SUPPORTED"]
        named = len({c.get("bug") for c in sup} & set(v["injected"]))
        out[sid] = (len(sup), len(cl), named, len(v["injected"]))
    return out


def ratios(rows: list[tuple[int, int, int, int]]) -> tuple[float, float]:
    s, n, nm, inj = (sum(r[i] for r in rows) for i in range(4))
    return (s / n if n else float("nan")), (nm / inj if inj else float("nan"))


def main() -> None:
    a, b = per_scenario(sys.argv[1]), per_scenario(sys.argv[2])
    ids = sorted(set(a) | set(b))
    za = {i: a.get(i, (0, 0, 0, 0)) for i in ids}
    zb = {i: b.get(i, (0, 0, 0, 0)) for i in ids}
    # scenarios where the run made no claim are absent from the judgement; their injected bugs still count
    pa, ra = ratios(list(za.values()))
    pb, rb = ratios(list(zb.values()))
    rng = random.Random(2026)
    dp, dr = [], []
    for _ in range(2000):
        smp = [rng.choice(ids) for _ in ids]
        xa, xb = ratios([za[i] for i in smp]), ratios([zb[i] for i in smp])
        if xa[0] == xa[0] and xb[0] == xb[0]:
            dp.append(xb[0] - xa[0])
        dr.append(xb[1] - xa[1])

    def ci(d: list[float]) -> list[float]:
        d = sorted(d)
        return [round(d[int(0.025 * len(d))], 3), round(d[int(0.975 * len(d)) - 1], 3)]

    print(json.dumps({"A": sys.argv[1], "B": sys.argv[2], "scenarios": len(ids),
                      "precision": {"A": round(pa, 3), "B": round(pb, 3), "diff_B_minus_A": round(pb - pa, 3), "ci95": ci(dp)},
                      "claim_recall": {"A": round(ra, 3), "B": round(rb, 3), "diff_B_minus_A": round(rb - ra, 3), "ci95": ci(dr)},
                      "distinct_claims": {"A": sum(v[1] for v in za.values()), "B": sum(v[1] for v in zb.values())}},
                     indent=1))


if __name__ == "__main__":
    main()
