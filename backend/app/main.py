"""FastAPI application entrypoint with CORS, lifecycle init, and stable error envelopes."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import router as api_router
from app.core.config import get_settings
from app.core.errors import AssessmentError
from app.core.sanitization import sanitize_value
from app.db.session import init_db

settings = get_settings()
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("tokenization.api")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    # Safe local bootstrap; production deployments should run `alembic upgrade head`.
    if settings.database_url.startswith("sqlite"):
        init_db()
    logger.info("Starting %s v%s (persist_raw_text=%s)", settings.app_name, settings.implementation_version, settings.persist_raw_text)
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=settings.implementation_version,
        description=(
            "Authoritative HTTP API for Topic 1 — Implement Tokens in Code. "
            "Core local algorithms run offline with no provider credentials."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Accept"],
    )

    @app.exception_handler(AssessmentError)
    async def handle_assessment_error(_request: Request, exc: AssessmentError) -> JSONResponse:
        run_id = getattr(exc, "run_id", None)
        return JSONResponse(
            status_code=exc.http_status,
            content=exc.to_payload(run_id=run_id),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        clean_errors = sanitize_value(
            [
                {
                    "loc": [str(part) for part in err.get("loc", ())],
                    "msg": err.get("msg", "Invalid value"),
                    "type": err.get("type", "validation_error"),
                }
                for err in exc.errors()
            ]
        )
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "request_validation_failed",
                    "category": "validation",
                    "message": "Request payload failed schema validation.",
                    "retryable": False,
                    "details": {"issues": clean_errors},
                },
                "run_id": None,
            },
        )

    @app.get("/", tags=["system"])
    def root() -> dict[str, str]:
        return {
            "service": settings.app_name,
            "version": settings.implementation_version,
            "docs": "/docs",
            "api_prefix": "/api/v1",
        }

    app.include_router(api_router)
    return app


app = create_app()
