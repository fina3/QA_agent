"""Public TaskFlow HTTP API. Contains no test-control or oracle routes."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, FastAPI, Query, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles

from .models import DEFAULT_PROJECT, NotFound, ValidationError
from .state import AppState

FRONTEND_DIST = Path(__file__).resolve().parents[1] / "frontend" / "dist"


def _err(status: int, field: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"detail": {"field": field, "message": message}})


def build_public_app(state: AppState) -> FastAPI:
    app = FastAPI(title="TaskFlow", docs_url=None, redoc_url=None, openapi_url=None)
    api = APIRouter(prefix="/api")

    @app.exception_handler(ValidationError)
    async def _val(_: Request, exc: ValidationError) -> JSONResponse:
        return _err(422, exc.field, exc.message)

    @app.exception_handler(NotFound)
    async def _nf(_: Request, exc: NotFound) -> JSONResponse:
        return _err(404, "id", "Not found")

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @api.get("/projects")
    def projects() -> list[dict[str, str]]:
        with state.lock:
            return [{"id": p.id, "name": p.name} for p in state.service.repo.projects()]

    @api.get("/tasks")
    def list_tasks(project: str = DEFAULT_PROJECT, q: str = "", status: str = "") -> dict[str, Any]:
        with state.lock:
            tasks, counts = state.service.board(project, q=q, status=status)
            return {"tasks": [t.public() for t in tasks], "counts": counts}

    @api.post("/tasks", status_code=201)
    def create(payload: dict[str, Any] = Body(...), project: str = DEFAULT_PROJECT) -> dict[str, Any]:
        with state.lock:
            return state.service.create(project, payload).public()

    @api.post("/tasks/undo")
    def undo() -> dict[str, Any]:
        with state.lock:
            return state.service.undo().public()

    @api.post("/tasks/bulk-status")
    def bulk(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        ids = [int(i) for i in payload.get("ids", [])]
        with state.lock:
            done = state.service.bulk_status(ids, str(payload.get("status")))
            return {"updated": [t.id for t in done]}

    @api.get("/tasks/export.csv")
    def export(project: str = DEFAULT_PROJECT) -> PlainTextResponse:
        with state.lock:
            body = state.service.export_csv(project)
        return PlainTextResponse(
            body, media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="tasks.csv"'},
        )

    @api.patch("/tasks/{task_id}")
    def patch(task_id: int, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        with state.lock:
            return state.service.update(task_id, payload).public()

    @api.post("/tasks/{task_id}/duplicate", status_code=201)
    def duplicate(task_id: int) -> dict[str, Any]:
        with state.lock:
            return state.service.duplicate(task_id).public()

    @api.delete("/tasks/{task_id}")
    def delete(task_id: int) -> dict[str, Any]:
        with state.lock:
            state.service.delete(task_id)
            return {"ok": True}

    @api.get("/activity")
    def activity(limit: int = Query(12, le=50)) -> list[dict[str, Any]]:
        with state.lock:
            return [
                {"id": a.id, "task_id": a.task_id, "action": a.action, "at": a.at}
                for a in state.service.repo.activity(limit)
            ]

    app.include_router(api)

    @app.get("/app-config.js")
    def app_config() -> Response:
        # UI behaviour configuration (like feature flags). It names behaviours, never bug IDs;
        # the policy never reads page JavaScript (its observation is an allowlisted DOM summary).
        cfg = {
            "wrapTitles": "card_title_nowrap" not in state.frontend_knobs,
            "toastFromResponse": "toast_success_on_reject" not in state.frontend_knobs,
            "escCloses": "escape_ignored" not in state.frontend_knobs,
            "boardResetsFilter": "board_keeps_filter" not in state.frontend_knobs,
            "escKeepsSearch": "escape_clears_search" not in state.frontend_knobs,
            "freshEditPriority": "edit_form_sticky_priority" not in state.frontend_knobs,
            "escDismissesToast": "escape_keeps_toast" not in state.frontend_knobs,
            "createKeepsView": "create_refetch_unscoped" not in state.frontend_knobs,
            "undoDisables": "undo_button_stays_enabled" not in state.frontend_knobs,
            "bulkClearsSelection": "bulk_selection_sticky" not in state.frontend_knobs,
            "bulkUsesCurrentStatus": "bulk_status_captured_on_select" not in state.frontend_knobs,
            "undoRefetches": "undo_skips_refetch" not in state.frontend_knobs,
            "dupSingleRequest": "duplicate_retries_created" not in state.frontend_knobs,
            "createKeepsLastTag": "create_tags_drop_last" not in state.frontend_knobs,
        }
        return Response(f"window.__TF_UI={json.dumps(cfg)};", media_type="application/javascript",
                        headers={"Cache-Control": "no-store"})

    if FRONTEND_DIST.exists():
        app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

        @app.get("/")
        def index() -> FileResponse:
            return FileResponse(FRONTEND_DIST / "index.html", headers={"Cache-Control": "no-store"})

    return app
