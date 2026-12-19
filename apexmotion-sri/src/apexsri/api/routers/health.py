"""Health check endpoint."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from apexsri.api.deps import get_orchestrator
from apexsri.cases.service import CaseOrchestrator

router = APIRouter(tags=["health"])


@router.get("/health")
def health(orchestrator: CaseOrchestrator = Depends(get_orchestrator)) -> dict[str, Any]:
    """Return API health, EURI readiness, and deterministic tool versions."""
    return orchestrator.health_metadata()
