"""TaskFlow server entrypoint.

Runs two uvicorn servers in one process, both bound to 127.0.0.1:
  * the public app (``--port``), the only thing the browser talks to;
  * the trusted control plane (``--control-port``), enabled only when
    ``BUGSCOUT_CONTROL_TOKEN`` is set, and requiring that token on every request.
The control plane is never mounted on the public route tree.
"""

from __future__ import annotations

import argparse
import asyncio
import hmac
import os
from typing import Any

import uvicorn
from fastapi import Body, FastAPI, Header, HTTPException

from .mutation_engine import UnknownMutation, catalog_version, resolve
from .routes import build_public_app
from .state import AppState


def build_control_app(state: AppState, token: str) -> FastAPI:
    ctl = FastAPI(title="TaskFlow control", docs_url=None, redoc_url=None, openapi_url=None)

    def _auth(x_control_token: str | None) -> None:
        if not x_control_token or not hmac.compare_digest(x_control_token, token):
            raise HTTPException(status_code=403, detail="forbidden")

    @ctl.get("/control/healthz")
    def health(x_control_token: str | None = Header(None)) -> dict[str, str]:
        _auth(x_control_token)
        return {"status": "ok", "catalog": catalog_version()}

    @ctl.post("/control/reset")
    def reset(payload: dict[str, Any] = Body(...), x_control_token: str | None = Header(None)) -> dict[str, Any]:
        _auth(x_control_token)
        try:
            ms = resolve(list(payload.get("bug_ids", [])))
        except UnknownMutation as exc:
            raise HTTPException(status_code=400, detail=f"unknown mutation {exc}") from exc
        gen = state.reset(str(payload["scenario_id"]), int(payload["seed"]), ms.backend_knobs, ms.frontend_knobs)
        return {"generation": gen, "n_mutations": len(ms.all_knobs)}

    @ctl.get("/control/snapshot")
    def snapshot(x_control_token: str | None = Header(None)) -> dict[str, Any]:
        _auth(x_control_token)
        with state.lock:
            tasks = state.service.repo.all_tasks(include_deleted=True)
            return {"tasks": [dict(t.public(), deleted=t.deleted_at is not None) for t in tasks],
                    "undo": state.service.repo.undo_ids()}

    return ctl


async def _serve(port: int, control_port: int, db_dir: str | None) -> None:
    state = AppState(db_dir)
    servers = [uvicorn.Server(uvicorn.Config(build_public_app(state), host="127.0.0.1", port=port,
                                             log_level="warning", access_log=False))]
    token = os.environ.get("BUGSCOUT_CONTROL_TOKEN")
    if token:
        servers.append(uvicorn.Server(uvicorn.Config(build_control_app(state, token), host="127.0.0.1",
                                                     port=control_port, log_level="warning",
                                                     access_log=False)))
    await asyncio.gather(*(s.serve() for s in servers))


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--control-port", type=int, default=8001)
    ap.add_argument("--db-dir", default=None)
    a = ap.parse_args(argv)
    asyncio.run(_serve(a.port, a.control_port, a.db_dir))


if __name__ == "__main__":
    main()
