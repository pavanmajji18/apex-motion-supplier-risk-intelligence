"""FastAPI dependency injection helpers."""

from __future__ import annotations

from fastapi import Request

from apexsri.cases.service import CaseOrchestrator


def get_orchestrator(request: Request) -> CaseOrchestrator:
    """Return the CaseOrchestrator bound to the FastAPI app state."""
    return request.app.state.orchestrator
