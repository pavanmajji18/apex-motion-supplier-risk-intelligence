"""Case orchestration uniting graph traversal, AP-01 coverage, agent, HITL, and audit."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel

from apexsri.agents.investigation.agent import InvestigationAgentRunner
from apexsri.config.settings import Settings, get_settings
from apexsri.exposure.calculator import COVERAGE_ENGINE_VERSION, CoverageCalculator
from apexsri.graph.store import GraphStore
from apexsri.graph.traversal import GRAPH_TOOL_VERSION, traverse_blast_radius
from apexsri.policy.approval import ActionDraft, ApprovalService
from apexsri.policy.audit import AuditEvent, AuditLogger
from apexsri.policy.guardrails import GUARDRAIL_VERSION, inspect_untrusted_text
from apexsri.tools.sri_tools import TOOL_VERSIONS


class CaseOrchestrator:
    """High-level coordinator for incident SR-2026-091 operations."""

    def __init__(
        self,
        *,
        settings: Settings | None = None,
        llm_override: BaseChatModel | None = None,
        checkpoint_db_path: str | Path | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        db_path = self.settings.resolved_sri_db_path
        self.graph_store = GraphStore(
            db_path=db_path,
            seed_path=self.settings.seed_file_path,
        )
        self.graph_store.ensure_seeded()

        self.calculator = CoverageCalculator()
        self.audit = AuditLogger(db_path=db_path)
        self.approvals = ApprovalService(db_path=db_path, audit_logger=self.audit)
        self.agent_runner = InvestigationAgentRunner(
            settings=self.settings,
            graph_store=self.graph_store,
            calculator=self.calculator,
            audit_logger=self.audit,
            approval_service=self.approvals,
            checkpoint_db_path=checkpoint_db_path,
            llm_override=llm_override,
        )

    def close(self) -> None:
        self.agent_runner.close()

    def get_case_overview(self, case_id: str = "SR-2026-091") -> dict[str, Any]:
        seed = self.graph_store.load_seed_metadata()
        incident = seed["incident"]
        if case_id != incident["case_id"]:
            raise KeyError(f"Case '{case_id}' not found.")
        coverage = self.get_coverage(case_id=case_id)
        graph_summary = self.get_graph_blast_radius(case_id=case_id)
        drafts = [d.to_dict() for d in self.approvals.list_drafts(case_id=case_id)]
        return {
            "incident": incident,
            "coverage": coverage,
            "graph": graph_summary,
            "drafts": drafts,
            "tool_versions": self.agent_runner.current_tool_versions(),
        }

    def get_graph_blast_radius(
        self,
        *,
        case_id: str = "SR-2026-091",
        start_site_id: str = "SITE-NC-FAB2",
    ) -> dict[str, Any]:
        if case_id != "SR-2026-091":
            raise KeyError(f"Case '{case_id}' not found.")
        digraph = self.graph_store.load_digraph()
        return traverse_blast_radius(digraph, start_site_id=start_site_id)

    def get_coverage(self, *, case_id: str = "SR-2026-091") -> dict[str, Any]:
        if case_id != "SR-2026-091":
            raise KeyError(f"Case '{case_id}' not found.")
        seed = self.graph_store.load_seed_metadata()
        metrics = seed["incident"]["operational_metrics"]
        result = self.calculator.assess(
            component_id=seed["incident"]["primary_component"],
            inventory_units=metrics["inventory_units"],
            daily_demand_units=metrics["daily_use_units"],
            incoming_shipment_units=metrics["incoming_shipment_units"],
            incoming_shipment_usable_day=metrics["incoming_shipment_usable_day"],
            horizon_days=14,
            carry_backlog=metrics["carry_backlog"],
        ).to_dict()
        result["assumptions"] = metrics.get("model_assumptions", [])
        return result

    def list_documents(self) -> list[dict[str, Any]]:
        docs: list[dict[str, Any]] = []
        if self.settings.documents_dir.exists():
            for path in sorted(self.settings.documents_dir.glob("*.txt")):
                raw = path.read_text(encoding="utf-8")
                sanitized = inspect_untrusted_text(raw, doc_id=path.stem)
                docs.append(
                    {
                        "doc_id": sanitized.doc_id,
                        "filename": path.name,
                        "injection_detected": sanitized.injection_detected,
                        "matched_patterns": list(sanitized.matched_patterns),
                        "wrapped_content": sanitized.wrapped_content,
                    }
                )
        return docs

    def run_investigation(
        self,
        *,
        case_id: str = "SR-2026-091",
        question: str,
        actor: str = "planner:web_user",
        thread_id: str | None = None,
    ) -> dict[str, Any]:
        if case_id != "SR-2026-091":
            raise KeyError(f"Case '{case_id}' not found.")
        return self.agent_runner.investigate(
            question=question,
            case_id=case_id,
            actor=actor,
            thread_id=thread_id,
        )

    def create_action_draft(
        self,
        *,
        case_id: str = "SR-2026-091",
        action_type: str,
        title: str,
        target_component: str = "MCU-X91",
        target_supplier: str | None = None,
        quantity: int | None = None,
        rationale: str,
        proposed_by: str,
    ) -> ActionDraft:
        if case_id != "SR-2026-091":
            raise KeyError(f"Case '{case_id}' not found.")
        return self.approvals.create_draft(
            case_id=case_id,
            action_type=action_type,
            title=title,
            target_component=target_component,
            target_supplier=target_supplier,
            quantity=quantity,
            rationale=rationale,
            proposed_by=proposed_by,
            tool_versions=self.agent_runner.current_tool_versions(),
        )

    def list_approvals(
        self,
        *,
        case_id: str | None = None,
        status: str | None = None,
    ) -> list[ActionDraft]:
        return self.approvals.list_drafts(case_id=case_id, status=status)

    def decide_approval(
        self,
        *,
        draft_id: str,
        decision: str,
        actor: str,
        reason: str = "",
        expected_version: int | None = None,
    ) -> dict[str, Any]:
        updated = self.approvals.decide(
            draft_id=draft_id,
            decision=decision,
            actor=actor,
            reason=reason,
            expected_version=expected_version,
            tool_versions=self.agent_runner.current_tool_versions(),
        )
        resumed_output: dict[str, Any] | None = None
        if updated.thread_id and (
            self.agent_runner._llm_override is not None or self.settings.has_valid_euri_key()
        ):
            try:
                resumed_output = self.agent_runner.resume_approval(
                    thread_id=updated.thread_id,
                    decision=decision,
                    actor=actor,
                    reason=reason,
                    case_id=updated.case_id,
                    already_decided=True,
                    final_status=updated.status,
                )
            except Exception:
                resumed_output = None

        return {
            "draft": updated.to_dict(),
            "agent_resume": resumed_output,
        }

    def list_audit_events(
        self,
        *,
        case_id: str | None = None,
        limit: int = 200,
    ) -> list[AuditEvent]:
        return self.audit.list_events(case_id=case_id, limit=limit)

    def health_metadata(self) -> dict[str, Any]:
        return {
            "status": "ok",
            "case_id": "SR-2026-091",
            "euri_configured": self.settings.has_valid_euri_key(),
            "euri_model": self.settings.euri_model,
            "tool_versions": {
                **TOOL_VERSIONS,
                "coverage_tool": COVERAGE_ENGINE_VERSION,
                "graph_tool": GRAPH_TOOL_VERSION,
                "guardrail_tool": GUARDRAIL_VERSION,
            },
        }
