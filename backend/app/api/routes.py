"""FastAPI endpoints for analysis, simulation, rewriting, and verification."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    ChatRequest,
    ChatResponse,
    RewriteRequest,
    RewriteResponse,
    SimulationRequest,
    SimulationResponse,
    VerifyRequest,
    VerifyResponse,
)
from app.services.analysis import (
    AnalysisService,
    AssistantService,
    RewriteService,
    SimulationService,
    VerifyService,
)

router = APIRouter(prefix="/api", tags=["intentmirror"])


def _analysis(request: Request) -> AnalysisService:
    return request.app.state.analysis_service


@router.get("/health")
def health(request: Request) -> dict[str, str]:
    settings = request.app.state.settings
    return {
        "status": "ok",
        "version": settings.app_version,
        "provider": request.app.state.analysis_service.provider_name,
        "storage": "none",
        "phase": "phase-1",
    }


@router.post("/analyze", response_model=AnalyzeResponse)
def analyze(payload: AnalyzeRequest, request: Request) -> AnalyzeResponse:
    return _analysis(request).analyze(payload)


@router.post("/simulate", response_model=SimulationResponse)
def simulate(payload: SimulationRequest, request: Request) -> SimulationResponse:
    service: SimulationService = request.app.state.simulation_service
    return service.simulate(payload)


@router.post("/rewrite", response_model=RewriteResponse)
def rewrite(payload: RewriteRequest, request: Request) -> RewriteResponse:
    service: RewriteService = request.app.state.rewrite_service
    return service.rewrite(payload)


@router.post("/verify", response_model=VerifyResponse)
def verify(payload: VerifyRequest, request: Request) -> VerifyResponse:
    service: VerifyService = request.app.state.verify_service
    return service.verify(payload)


@router.post("/chat", response_model=ChatResponse)
def chat(payload: ChatRequest, request: Request) -> ChatResponse:
    service: AssistantService = request.app.state.assistant_service
    return service.chat(payload)
