"""Tests for Check 6: Human-in-the-Loop approval gate and append-only audit log."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import pytest
from langchain_core.messages import AIMessage, ToolMessage

from apexsri.agents.investigation.agent import InvestigationAgentRunner
from apexsri.config.settings import PROJECT_ROOT, Settings
from apexsri.policy.approval import ApprovalService, VersionConflictError
from apexsri.policy.audit import AuditLogger


class ScriptedDraftLLM:
    """Deterministic chat double that triggers draft_supplier_switch on turn 1."""

    def __init__(self, tool_name: str = "draft_supplier_switch") -> None:
        self.tool_name = tool_name

    def bind_tools(self, tools: list[Any]) -> ScriptedDraftLLM:
        del tools
        return self

    def invoke(self, messages: list[Any]) -> AIMessage:
        last = messages[-1]
        content_str = str(getattr(last, "content", ""))
        if "[HUMAN_APPROVAL_GATE_RESOLVED]" in content_str:
            return AIMessage(content=f"Workflow completed after human decision: {content_str}")
        if not any(isinstance(m, ToolMessage) for m in messages):
            args = (
                {"component_id": "MCU-X91", "alternate_supplier_id": "SUP-ALT-VORTEX", "quantity": 25000}
                if self.tool_name == "draft_supplier_switch"
                else {"component_id": "MCU-X91", "quantity": 80000}
            )
            return AIMessage(
                content="",
                tool_calls=[{"id": "tc_draft_1", "name": self.tool_name, "args": args}],
            )
        return AIMessage(content="Draft processed.")


def _make_settings(tmp_path: Path) -> Settings:
    return Settings(
        EURI_API_KEY="",
        LANGCHAIN_TRACING_V2=False,
        SRI_DB_PATH=str(tmp_path / "sri.db"),
        AGENT_CHECKPOINT_DB_PATH=str(tmp_path / "ckpt.db"),
    )


def test_audit_log_is_append_only_and_captures_required_fields(tmp_path: Path) -> None:
    db_path = tmp_path / "audit.db"
    audit = AuditLogger(db_path)

    event = audit.record_event(
        case_id="SR-2026-091",
        who="planner:ananya",
        what="TEST_AUDIT_EVENT",
        inputs={"component": "MCU-X91", "qty": 142000},
        tool_versions={"coverage_tool": "ap01-coverage-v1.0.0"},
        outcome="RECORDED",
    )

    assert event.who == "planner:ananya"
    assert event.what == "TEST_AUDIT_EVENT"
    assert event.when.endswith("Z")
    assert event.inputs == {"component": "MCU-X91", "qty": 142000}
    assert event.tool_versions == {"coverage_tool": "ap01-coverage-v1.0.0"}

    # SQLite triggers must reject both UPDATE and DELETE on audit_events
    conn = sqlite3.connect(str(db_path))
    try:
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            conn.execute("UPDATE audit_events SET outcome = 'TAMPERED' WHERE audit_id = ?", (event.audit_id,))
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            conn.execute("DELETE FROM audit_events WHERE audit_id = ?", (event.audit_id,))
    finally:
        conn.close()


def test_langgraph_pauses_action_draft_and_resumes_on_human_approval(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    runner = InvestigationAgentRunner(
        settings=settings,
        llm_override=ScriptedDraftLLM("draft_supplier_switch"),
    )
    try:
        paused = runner.investigate(
            question="Draft a switch for MCU-X91 to the alternate supplier.",
            case_id="SR-2026-091",
            actor="planner:ananya",
            thread_id="thr-hitl-approve",
        )
        assert paused["paused_for_approval"] is True
        assert len(paused["interrupts"]) == 1
        draft_id = paused["interrupts"][0]["draft_id"]

        draft_before = runner.approvals.get_draft(draft_id)
        assert draft_before.status == "PENDING_APPROVAL"

        # Non-human actor and originator self-approval must both fail
        with pytest.raises(PermissionError):
            runner.approvals.decide(draft_id=draft_id, decision="approve", actor="agent")
        with pytest.raises(PermissionError):
            runner.approvals.decide(draft_id=draft_id, decision="approve", actor="planner:ananya")

        resumed = runner.resume_approval(
            thread_id="thr-hitl-approve",
            decision="approve",
            actor="approver:rohan",
            reason="Verified dual-source waiver with SQE",
        )
        assert resumed["paused_for_approval"] is False
        assert "EXECUTED" in resumed["answer"]

        draft_after = runner.approvals.get_draft(draft_id)
        assert draft_after.status == "EXECUTED"
        assert draft_after.decided_by == "approver:rohan"

        events = runner.audit.list_events(case_id="SR-2026-091")
        whats = [e.what for e in events]
        assert "INVESTIGATION_STARTED" in whats
        assert "ACTION_DRAFT_CREATED:switch_supplier" in whats
        assert "HITL_APPROVAL_PAUSED" in whats
        assert "UNAUTHORIZED_APPROVAL_ATTEMPT" in whats
        assert "SELF_APPROVAL_BLOCKED" in whats
        assert "HUMAN_APPROVAL_GRANTED:switch_supplier" in whats
        assert "ACTION_EXECUTED:switch_supplier" in whats
        for ev in events:
            assert ev.who
            assert ev.what
            assert ev.when
            assert isinstance(ev.inputs, dict)
            assert isinstance(ev.tool_versions, dict)
    finally:
        runner.close()


def test_expedite_draft_rejection_and_version_conflict(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    runner = InvestigationAgentRunner(
        settings=settings,
        llm_override=ScriptedDraftLLM("draft_expedite_shipment"),
    )
    try:
        paused = runner.investigate(
            question="Draft an expedite request for the incoming 80,000-unit shipment.",
            case_id="SR-2026-091",
            actor="planner:ananya",
            thread_id="thr-hitl-reject",
        )
        draft_id = paused["interrupts"][0]["draft_id"]

        # Stale version must fail
        with pytest.raises(VersionConflictError):
            runner.approvals.decide(
                draft_id=draft_id,
                decision="reject",
                actor="approver:rohan",
                expected_version=99,
            )

        resumed = runner.resume_approval(
            thread_id="thr-hitl-reject",
            decision="reject",
            actor="approver:rohan",
            reason="Expedite air freight quote unverified",
        )
        assert "REJECTED" in resumed["answer"]

        draft_after = runner.approvals.get_draft(draft_id)
        assert draft_after.status == "REJECTED"
        whats = [e.what for e in runner.audit.list_events(case_id="SR-2026-091")]
        assert "HUMAN_APPROVAL_REJECTED:expedite_shipment" in whats
        assert "ACTION_EXECUTED:expedite_shipment" not in whats
    finally:
        runner.close()
