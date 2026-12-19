"""Human approval drafts, decision gate, and append-only audit log endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from apexsri.api.deps import get_orchestrator
from apexsri.api.schemas import CreateDraftRequest, DecisionRequest
from apexsri.cases.service import CaseOrchestrator
from apexsri.policy.approval import VersionConflictError

router = APIRouter(prefix="/api/v1", tags=["approvals-and-audit"])


@router.post("/cases/{case_id}/drafts", status_code=201)
def create_action_draft(
    case_id: str,
    body: CreateDraftRequest,
    orchestrator: CaseOrchestrator = Depends(get_orchestrator),
) -> dict[str, Any]:
    """Create a PENDING_APPROVAL action draft requiring human sign-off."""
    try:
        draft = orchestrator.create_action_draft(
            case_id=case_id,
            action_type=body.action_type,
            title=body.title,
            target_component=body.target_component,
            target_supplier=body.target_supplier,
            quantity=body.quantity,
            rationale=body.rationale,
            proposed_by=body.proposed_by,
        )
        return draft.to_dict()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/approvals")
def list_approvals(
    case_id: str | None = None,
    status: str | None = None,
    orchestrator: CaseOrchestrator = Depends(get_orchestrator),
) -> dict[str, Any]:
    """List action drafts awaiting or decided by human approval."""
    drafts = orchestrator.list_approvals(case_id=case_id, status=status)
    return {"items": [d.to_dict() for d in drafts], "count": len(drafts)}


@router.post("/approvals/{draft_id}/decision")
def decide_approval(
    draft_id: str,
    body: DecisionRequest,
    orchestrator: CaseOrchestrator = Depends(get_orchestrator),
) -> dict[str, Any]:
    """Approve or reject a pending action draft with policy and audit enforcement."""
    try:
        return orchestrator.decide_approval(
            draft_id=draft_id,
            decision=body.decision,
            actor=body.actor,
            reason=body.reason,
            expected_version=body.expected_version,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except VersionConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/audit")
def list_audit_events(
    case_id: str | None = None,
    limit: int = 200,
    orchestrator: CaseOrchestrator = Depends(get_orchestrator),
) -> dict[str, Any]:
    """Return chronological entries from the append-only audit log."""
    events = orchestrator.list_audit_events(case_id=case_id, limit=limit)
    return {"items": [e.to_dict() for e in events], "count": len(events)}
