"""FastAPI contract and integration tests."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, ToolMessage

from apexsri.api.main import create_app
from apexsri.cases.service import CaseOrchestrator
from apexsri.config.settings import Settings


class DeterministicInvestigationLLM:
    """Offline test double invoking graph and coverage tools before answering."""

    def bind_tools(self, tools: list[Any]) -> DeterministicInvestigationLLM:
        del tools
        return self

    def invoke(self, messages: list[Any]) -> AIMessage:
        tool_msgs = [m for m in messages if isinstance(m, ToolMessage)]
        if not tool_msgs:
            return AIMessage(
                content="",
                tool_calls=[
                    {"id": "tc_g", "name": "query_supply_graph", "args": {"start_site_id": "SITE-NC-FAB2"}},
                    {"id": "tc_c", "name": "calculate_ap01_coverage", "args": {"component_id": "MCU-X91"}},
                    {"id": "tc_d", "name": "inspect_supplier_documents", "args": {"query": "NanoCore MCU-X91"}},
                ],
            )
        return AIMessage(
            content=(
                "Exposure assessment for SR-2026-091: MCU-X91 has 142,000 units on hand at 18,500/day "
                "(7.7 days of cover; first shortage on Day 8; 24,500-unit shortage across Days 1-9 before "
                "the 80,000-unit shipment is usable on Day 10). Affected plants: Bengaluru, Pune, Munich. "
                "Affected products: Battery ECU, Motor Controller, Power-Management Unit. "
                "Uncertainty: Tier-1 link to NanoCore is Inferred/Unverified."
            )
        )


def _client(tmp_path: Path) -> TestClient:
    settings = Settings(
        EURI_API_KEY="",
        LANGCHAIN_TRACING_V2=False,
        SRI_DB_PATH=str(tmp_path / "api_sri.db"),
        AGENT_CHECKPOINT_DB_PATH=str(tmp_path / "api_ckpt.db"),
    )
    orch = CaseOrchestrator(settings=settings, llm_override=DeterministicInvestigationLLM())
    app = create_app(settings=settings, orchestrator_override=orch)
    return TestClient(app)


def test_health_case_graph_and_coverage_endpoints(tmp_path: Path) -> None:
    with _client(tmp_path) as client:
        health_res = client.get("/health")
        assert health_res.status_code == 200
        assert health_res.json()["case_id"] == "SR-2026-091"

        case_res = client.get("/api/v1/cases/SR-2026-091")
        assert case_res.status_code == 200
        data = case_res.json()
        assert data["coverage"]["days_of_cover_approx"] == 7.7
        assert data["coverage"]["shortage_days_1_to_9"] == 24500.0

        graph_res = client.get("/api/v1/cases/SR-2026-091/graph")
        assert graph_res.status_code == 200
        assert len(graph_res.json()["affected_plants"]) == 3

        cov_res = client.get("/api/v1/cases/SR-2026-091/coverage")
        assert cov_res.status_code == 200
        assert cov_res.json()["first_shortage_day"] == 8

        docs_res = client.get("/api/v1/cases/SR-2026-091/documents")
        assert docs_res.status_code == 200
        assert any(d["injection_detected"] for d in docs_res.json()["documents"])


def test_investigate_and_approval_flow_endpoints(tmp_path: Path) -> None:
    with _client(tmp_path) as client:
        inv_res = client.post(
            "/api/v1/cases/SR-2026-091/investigate",
            json={
                "question": "Do we have exposure to NanoCore, how serious is it, when could production be affected, and what are our options?",
                "actor": "planner:ananya",
            },
        )
        assert inv_res.status_code == 200
        inv_body = inv_res.json()
        assert "142,000" in inv_body["answer"]
        assert "24,500" in inv_body["answer"]
        assert {tc["name"] for tc in inv_body["tool_calls"]} == {
            "query_supply_graph",
            "calculate_ap01_coverage",
            "inspect_supplier_documents",
        }

        draft_res = client.post(
            "/api/v1/cases/SR-2026-091/drafts",
            json={
                "action_type": "switch_supplier",
                "title": "Switch MCU-X91 to Vortex Microelectronics GmbH",
                "target_component": "MCU-X91",
                "target_supplier": "SUP-ALT-VORTEX",
                "quantity": 25000,
                "rationale": "Cover 24,500-unit Days 1-9 shortfall pending qualification",
                "proposed_by": "planner:ananya",
            },
        )
        assert draft_res.status_code == 201
        draft = draft_res.json()
        assert draft["status"] == "PENDING_APPROVAL"

        # Non-human actor blocked with 403
        bad_actor_res = client.post(
            f"/api/v1/approvals/{draft['draft_id']}/decision",
            json={"decision": "approve", "actor": "agent", "reason": "Unauthorized"},
        )
        assert bad_actor_res.status_code == 403

        # Valid human approval succeeds
        approve_res = client.post(
            f"/api/v1/approvals/{draft['draft_id']}/decision",
            json={
                "decision": "approve",
                "actor": "approver:rohan",
                "reason": "Approved dual-source mitigation",
                "expected_version": 1,
            },
        )
        assert approve_res.status_code == 200
        assert approve_res.json()["draft"]["status"] == "EXECUTED"

        audit_res = client.get("/api/v1/audit?case_id=SR-2026-091")
        assert audit_res.status_code == 200
        assert audit_res.json()["count"] >= 5
