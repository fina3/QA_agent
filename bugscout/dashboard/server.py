"""Local dashboard. Every number it shows is read from run files under ``artifacts/runs`` (and the
live-session directory written by ``bugscout demo``). Nothing is hard-coded or simulated."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse

from bugscout.telemetry.aggregate import summarize
from bugscout.telemetry.logging import read_jsonl

ASSETS = Path(__file__).parent / "assets"


def _safe(root: Path, rel: str) -> Path:
    p = (root / rel).resolve()
    if not str(p).startswith(str(root.resolve())):
        raise HTTPException(403)
    if not p.exists():
        raise HTTPException(404)
    return p


def build_app(runs_root: str, live_dir: str = "artifacts/live") -> FastAPI:
    root = Path(runs_root)
    live = Path(live_dir)
    app = FastAPI(title="BugScout dashboard", docs_url=None, redoc_url=None)

    def run_dirs() -> list[Path]:
        return sorted((p for p in root.iterdir() if p.is_dir() and (p / "manifest.json").exists()),
                      key=lambda p: p.stat().st_mtime, reverse=True) if root.exists() else []

    @app.get("/", response_class=HTMLResponse)
    def index() -> str:
        return (ASSETS / "index.html").read_text()

    @app.get("/api/runs")
    def runs() -> list[dict[str, Any]]:
        out = []
        for d in run_dirs():
            m = json.loads((d / "manifest.json").read_text())
            out.append({"run_id": d.name, "kind": m.get("kind"), "split": m.get("split"), "executor": m.get("executor"),
                        "provider": m.get("provider"), "live": m.get("live"), "started_at": m.get("started_at"),
                        "finished_at": m.get("finished_at"), "seed": m.get("seed"), "shaping": m.get("shaping")})
        return out

    @app.get("/api/run/{run_id}")
    def run(run_id: str) -> dict[str, Any]:
        d = _safe(root, run_id)
        m = json.loads((d / "manifest.json").read_text())
        eps = read_jsonl(d / "episodes.jsonl")
        steps = read_jsonl(d / "steps.jsonl")
        res: dict[str, Any] = {"manifest": m, "workers": read_jsonl(d / "workers.jsonl")}
        if eps:
            res["summary"] = summarize(eps, m.get("strata"), resamples=1000)
            fps = read_jsonl(d / "findings.jsonl")
            seen: dict[str, dict[str, Any]] = {}
            for f in fps:  # bug feed: unique fingerprints, first sighting
                if f["oracle_status"] == "verified" and f["fingerprint"] not in seen:
                    seen[f["fingerprint"]] = f
            res["bug_feed"] = sorted(seen.values(), key=lambda f: f["fingerprint"])
            res["findings_total"] = len(fps)
            lat = [s["elapsed_ms"] for s in steps if s.get("action_valid")]
            res["resources"] = {"devbox_minutes": m.get("devbox_minutes"), "steps": len(steps),
                                "mean_step_latency_ms": round(sum(lat) / len(lat), 1) if lat else None,
                                "episodes": len(eps), "wall_clock_s": m.get("wall_clock_s")}
        if (d / "train_episodes.jsonl").exists():
            tr = read_jsonl(d / "train_episodes.jsonl")
            k = max(1, len(tr) // 300)
            res["training"] = [{kk: r[kk] for kk in ("timestep", "return", "verified_unique", "workflows", "epsilon")}
                               for r in tr[::k]]
            res["validation"] = read_jsonl(d / "validation.jsonl")
        return res

    @app.get("/api/file/{run_id}/{path:path}")
    def file(run_id: str, path: str) -> FileResponse:
        return FileResponse(_safe(root / run_id, path))

    @app.get("/api/live")
    def live_state() -> dict[str, Any]:
        state = live / "state.json"
        if not state.exists():
            return {"active": False}
        return {"active": True, **json.loads(state.read_text())}

    @app.get("/api/live/frame.png")
    def live_frame() -> FileResponse:
        return FileResponse(_safe(live, "frame.png"), headers={"Cache-Control": "no-store"})

    return app


def serve(runs_root: str, port: int) -> None:
    print(f"BugScout dashboard on http://127.0.0.1:{port}  (reading {runs_root})")
    uvicorn.run(build_app(runs_root), host="127.0.0.1", port=port, log_level="warning")
