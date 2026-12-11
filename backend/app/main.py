"""FastAPI application entry point."""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import router
from app.config import Settings, get_settings
from app.llm.wrapper import LLMInvocationError
from app.services.analysis import (
    AnalysisService,
    AssistantService,
    RewriteService,
    SimulationService,
    VerifyService,
)


def configure_logging(settings: Settings) -> None:
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings)

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "IntentMirror analyzes how a draft may be read, captures the sender's confirmed "
            "intent, and verifies that rewrites preserve it. No storage by default."
        ),
    )
    app.state.settings = settings
    app.state.analysis_service = AnalysisService(settings)
    app.state.simulation_service = SimulationService(settings)
    app.state.rewrite_service = RewriteService(settings)
    app.state.verify_service = VerifyService(settings)
    app.state.assistant_service = AssistantService(settings)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type"],
    )
    app.include_router(router)

    @app.get("/")
    def root() -> dict[str, str]:
        return {
            "name": "IntentMirror API",
            "docs": "/docs",
            "health": "/api/health",
            "storage": "none",
        }

    @app.exception_handler(LLMInvocationError)
    async def llm_error_handler(
        request: Request,
        exc: LLMInvocationError,
    ) -> JSONResponse:
        del request
        return JSONResponse(
            status_code=503,
            content={
                "error": {
                    "code": "llm_unavailable",
                    "message": str(exc),
                }
            },
        )

    return app


app = create_app()
