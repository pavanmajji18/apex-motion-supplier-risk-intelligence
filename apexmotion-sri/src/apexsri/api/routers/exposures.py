"""Case overview, graph blast-radius, and AP-01 exposure endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from apexsri.api.deps import get_orchestrator
from apexsri.cases.service import CaseOrchestrator

router = APIRouter(prefix="/api/v1/cases", tags=["cases-and-exposure"])


@router.get("/{case_id}")
def get_case(
    case_id: str,
    orchestrator: CaseOrchestrator = Depends(get_orchestrator),
) -> dict[str, Any]:
    """Return case summary, AP-01 coverage, graph blast radius, and drafts."""
    try:
        return orchestrator.get_case_overview(case_id=case_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{case_id}/graph")
def get_case_graph(
    case_id: str,
    start_site_id: str = "SITE-NC-FAB2",
    orchestrator: CaseOrchestrator = Depends(get_orchestrator),
) -> dict[str, Any]:
    """Return deterministic graph walk from the NanoCore site to orders and alternates."""
    try:
        return orchestrator.get_graph_blast_radius(case_id=case_id, start_site_id=start_site_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/{case_id}/coverage")
def get_case_coverage(
    case_id: str,
    orchestrator: CaseOrchestrator = Depends(get_orchestrator),
) -> dict[str, Any]:
    """Return deterministic AP-01 days of cover and Day 1-9 shortage projection."""
    try:
        return orchestrator.get_coverage(case_id=case_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{case_id}/documents")
def get_case_documents(
    case_id: str,
    orchestrator: CaseOrchestrator = Depends(get_orchestrator),
) -> dict[str, Any]:
    """Return inspected supplier documents with untrusted-data security status."""
    if case_id != "SR-2026-091":
        raise HTTPException(status_code=404, detail=f"Case '{case_id}' not found.")
    return {"case_id": case_id, "documents": orchestrator.list_documents()}
