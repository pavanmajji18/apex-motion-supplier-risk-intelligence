"""FastAPI application factory for ApexMotion SRI vertical slice."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI

from apexsri.api.routers import approvals, exposures, health, investigations
from apexsri.cases.service import CaseOrchestrator
from apexsri.config.settings import Settings


def create_app(
    *,
    settings: Settings | None = None,
    orchestrator_override: CaseOrchestrator | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        owns_orchestrator = orchestrator_override is None
        orch = orchestrator_override or CaseOrchestrator(settings=settings)
        app.state.orchestrator = orch
        try:
            yield
        finally:
            if owns_orchestrator:
                orch.close()

    app = FastAPI(
        title="ApexMotion Supplier Risk Intelligence API",
        version="0.1.0",
        description="First working slice for Incident SR-2026-091 (NanoCore / MCU-X91).",
        lifespan=lifespan,
    )

    app.include_router(health.router)
    app.include_router(exposures.router)
    app.include_router(investigations.router)
    app.include_router(approvals.router)
    return app


app = create_app()
