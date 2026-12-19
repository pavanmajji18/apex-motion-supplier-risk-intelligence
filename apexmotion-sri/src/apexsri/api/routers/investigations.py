"""LangGraph EURI investigation endpoint."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from apexsri.api.deps import get_orchestrator
from apexsri.api.schemas import InvestigateRequest
from apexsri.cases.service import CaseOrchestrator

router = APIRouter(prefix="/api/v1/cases", tags=["investigations"])


@router.post("/{case_id}/investigate")
def investigate_case(
    case_id: str,
    body: InvestigateRequest,
    orchestrator: CaseOrchestrator = Depends(get_orchestrator),
) -> dict[str, Any]:
    """Invoke the EURI-backed LangGraph investigation agent for the case."""
    try:
        return orchestrator.run_investigation(
            case_id=case_id,
            question=body.question,
            actor=body.actor,
            thread_id=body.thread_id,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
