"""HTTP API and web UI. Stateless: nothing is stored, no document content is logged, every request is independent.

    uvicorn phoenix.api.app:app --host 0.0.0.0 --port 10000
"""
from __future__ import annotations

import base64
import binascii
import hmac
import threading
import time
from collections import defaultdict
from pathlib import Path
from typing import Callable, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field

from phoenix import __version__

from . import services
from .settings import Settings

STATIC = Path(__file__).parent / "static"
CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; "
       "frame-src 'none'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")

HEAVY_COST = 5


# ---------------------------------------------------------------- request models
class JobIn(BaseModel):
    title: str = Field(max_length=200)
    required: list[str] = Field(default_factory=list, max_length=50)
    preferred: list[str] = Field(default_factory=list, max_length=50)


class SourceIn(BaseModel):
    source: str


class ViewIn(SourceIn):
    view: str = Field(max_length=100)
    job: JobIn | None = None


class ImportIn(BaseModel):
    filename: str = Field(default="upload", max_length=200)
    data_base64: str


class DraftIn(BaseModel):
    verb: str = Field(max_length=40)
    slots: dict[str, str | list[str]]


Styles = Field(default="classic", max_length=20)


class ScoreIn(ViewIn):
    representations: list[str] = Field(default_factory=lambda: ["pdf"], max_length=8)
    style: str = Styles
    headings: str = Field(default="standard", max_length=20)
    normalise: bool = False
    max_pages: int | None = Field(default=None, ge=1, le=10)


class OptimiseIn(ViewIn):
    job: JobIn
    target: float = Field(default=99.0, ge=0, le=100)
    budget: int = Field(default=24, ge=1, le=500)
    max_pages: int = Field(default=2, ge=1, le=10)
    mode: Literal["climb", "grid"] = "climb"
    content: bool = True
    content_target: float = Field(default=0.95, ge=0, le=1)
    max_additions: int = Field(default=10, ge=0, le=30)


class BuildIn(ViewIn):
    formats: list[str] = Field(default_factory=lambda: ["pdf", "docx", "json"], max_length=10)
    style: str = Styles
    headings: str = Field(default="standard", max_length=20)
    max_pages: int | None = Field(default=None, ge=1, le=10)
    embed_json: bool = False


# ---------------------------------------------------------------- app
def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or Settings.from_env()
    app = FastAPI(title="PHOENIX CVML", version=__version__, docs_url=None, redoc_url=None, openapi_url=None)
    heavy = threading.BoundedSemaphore(cfg.max_concurrent)
    hits: dict[str, list[float]] = defaultdict(list)
    lock = threading.Lock()

    if cfg.cors_origins:
        app.add_middleware(CORSMiddleware, allow_origins=list(cfg.cors_origins), allow_methods=["GET", "POST"],
                           allow_headers=["Content-Type", "Authorization", "X-API-Key"])

    @app.middleware("http")
    async def guard(request: Request, call_next: Callable):
        path = request.url.path
        if path.startswith("/api/"):
            if cfg.api_token and path != "/api/config":
                supplied = request.headers.get("x-api-key") or request.headers.get("authorization", "").removeprefix("Bearer ")
                if not hmac.compare_digest(supplied.encode(), cfg.api_token.encode()):
                    return JSONResponse({"detail": "missing or invalid API token"}, status_code=401)
            length = int(request.headers.get("content-length") or 0)
            limit = int(cfg.max_upload_bytes * 1.4) + 4096 if path == "/api/import" else cfg.max_source_bytes * 2 + 4096
            if length > limit:  # JSON envelope + escapes (uploads travel as base64: about 4/3 of the file size)
                what = f"{cfg.max_upload_mb} MB file" if path == "/api/import" else f"about {cfg.max_source_kb} KB of CVML"
                return JSONResponse({"detail": f"request too large (limit {what})"}, status_code=413)
            if cfg.rate_limit_per_min and request.method == "POST":
                cost = HEAVY_COST if path in ("/api/score", "/api/optimise", "/api/build", "/api/preview", "/api/import") else 1
                key = request.client.host if request.client else "unknown"
                now = time.monotonic()
                with lock:
                    window = [t for t in hits[key] if now - t < 60]
                    if len(window) + cost > cfg.rate_limit_per_min:
                        hits[key] = window
                        return JSONResponse({"detail": "rate limit exceeded; wait a minute"}, status_code=429,
                                            headers={"Retry-After": "60"})
                    window.extend([now] * cost)
                    hits[key] = window
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = CSP
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Cache-Control"] = "no-store" if path.startswith("/api/") else response.headers.get(
            "Cache-Control", "no-cache")
        return response

    @app.exception_handler(services.UserError)
    async def user_error(_: Request, exc: services.UserError):
        return JSONResponse({"detail": str(exc), "diagnostics": exc.diagnostics}, status_code=exc.status)

    def sized(body: SourceIn) -> SourceIn:
        """Reject oversized CVML (called explicitly: a Depends() here would re-type every body as SourceIn)."""
        if len(body.source.encode("utf-8")) > cfg.max_source_bytes:
            raise HTTPException(413, f"CVML source is over the {cfg.max_source_kb} KB limit")
        return body

    def run_heavy(fn: Callable, *a):
        if not heavy.acquire(blocking=False):
            raise HTTPException(503, "the server is busy with other requests; try again in a moment",
                                headers={"Retry-After": "5"})
        try:
            return fn(*a)
        finally:
            heavy.release()

    # ---- meta
    @app.get("/healthz", include_in_schema=False)
    def healthz() -> dict:
        return {"status": "ok", "version": __version__}

    @app.get("/api/config")
    def get_config() -> dict:
        return services.config(cfg)

    @app.get("/api/example")
    def example() -> Response:
        return Response((STATIC / "example.cvml").read_text(encoding="utf-8"), media_type="text/plain; charset=utf-8")

    # ---- light endpoints
    @app.post("/api/check")
    def check(body: SourceIn) -> dict:
        sized(body)
        return services.check(body.source)

    @app.post("/api/tailor")
    def tailor(body: ViewIn) -> dict:
        sized(body)
        return services.tailor_view(body.source, body.view, body.job.model_dump() if body.job else None)

    @app.post("/api/draft")
    def draft(body: DraftIn) -> dict:
        return services.draft(body.verb, body.slots)

    # ---- heavy endpoints (CPU): concurrency-capped
    @app.post("/api/import")
    def import_cv(body: ImportIn) -> dict:
        if not cfg.enable_import:
            raise HTTPException(403, "CV import is disabled on this server")
        try:
            data = base64.b64decode(body.data_base64, validate=True)
        except (binascii.Error, ValueError):
            raise HTTPException(422, "the file data is not valid base64") from None
        if len(data) > cfg.max_upload_bytes:
            raise HTTPException(413, f"the file is over the {cfg.max_upload_mb} MB limit")
        return run_heavy(services.import_cv, data, body.filename)

    @app.post("/api/score")
    def score(body: ScoreIn) -> dict:
        sized(body)
        return run_heavy(services.score, body.source, body.view, body.job.model_dump() if body.job else None,
                         body.representations, body.style, body.headings, body.normalise, body.max_pages)

    @app.post("/api/optimise")
    def optimise(body: OptimiseIn) -> dict:
        sized(body)
        return run_heavy(services.optimise, body.source, body.view, body.job.model_dump(), body.target, body.budget,
                         body.max_pages, body.mode, body.content, body.content_target, body.max_additions,
                         cfg.max_optimise_budget)

    @app.post("/api/build")
    def build(body: BuildIn) -> Response:
        sized(body)
        data = run_heavy(services.build_zip, body.source, body.view, body.formats, body.style, body.headings,
                         body.max_pages, body.embed_json)
        return Response(data, media_type="application/zip",
                        headers={"Content-Disposition": f'attachment; filename="cv-{body.view}.zip"'})

    @app.post("/api/preview")
    def preview(body: BuildIn) -> dict:
        sized(body)
        return run_heavy(services.preview_pages, body.source, body.view, body.style, body.headings, body.max_pages)

    # ---- UI
    @app.get("/favicon.ico", include_in_schema=False)
    def favicon() -> Response:
        return Response(status_code=204)

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    for name in ("app.js", "style.css"):
        app.add_api_route(f"/static/{name}", (lambda n=name: FileResponse(STATIC / n)), methods=["GET"],
                          include_in_schema=False)
    return app


app = create_app()
