"""Tests for Check 5: LangGraph investigation agent on the EURI API."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest
from langchain_core.messages import AIMessage, ToolMessage

from apexsri.agents.investigation.agent import InvestigationAgentRunner
from apexsri.config.settings import Settings, get_settings

CORE_QUESTION = (
    "Do we have exposure to NanoCore, how serious is it, when could production be "
    "affected, and what are our options?"
)


class ScriptedInvestigationLLM:
    """Offline test double verifying tool calling and grounded reporting."""

    def bind_tools(self, tools: list[Any]) -> ScriptedInvestigationLLM:
        del tools
        return self

    def invoke(self, messages: list[Any]) -> AIMessage:
        tool_msgs = [m for m in messages if isinstance(m, ToolMessage)]
        if not tool_msgs:
            return AIMessage(
                content="",
                tool_calls=[
                    {"id": "call_graph", "name": "query_supply_graph", "args": {"start_site_id": "SITE-NC-FAB2"}},
                    {"id": "call_cov", "name": "calculate_ap01_coverage", "args": {"component_id": "MCU-X91"}},
                    {"id": "call_doc", "name": "inspect_supplier_documents", "args": {"query": "NanoCore MCU-X91"}},
                ],
            )
        return AIMessage(
            content=(
                "Yes, there is indirect exposure to NanoCore via MCU-X91, though the Tier-1 link "
                "from NanoCore Fab-2 to Helios Automotive Electronics is Inferred (EDGE-02) and "
                "SOURCES_FROM is Unverified (EDGE-03). Downstream Confirmed links (EDGE-08..EDGE-17) "
                "show MCU-X91 impacts Battery ECU, Motor Controller, and Power-Management Unit across "
                "Bengaluru, Pune, and Munich, plus customer orders ORD-2026-4101..4104.\n"
                "Deterministic AP-01 coverage: 142,000 units on hand at 18,500 units/day gives 7.7 "
                "days of cover (7.675676 exact). Production runs short on Day 8 (-6,000) with a "
                "24,500-unit shortage across Days 1-9 before the 80,000-unit shipment is usable on Day 10.\n"
                "Options (Assumed pending validation): (1) Switch partial allocation to Declared alternate "
                "Vortex Microelectronics GmbH (EDGE-05/06), or (2) Expedite the incoming 80,000-unit shipment. "
                "Uncertainties: sub-tier link verification, pooled stock vs. plant split, and alternate qualification."
            )
        )


def test_agent_investigation_offline_calls_graph_and_coverage_tools(tmp_path: Path) -> None:
    settings = Settings(
        EURI_API_KEY="",
        LANGCHAIN_TRACING_V2=False,
        SRI_DB_PATH=str(tmp_path / "agent_sri.db"),
        AGENT_CHECKPOINT_DB_PATH=str(tmp_path / "agent_ckpt.db"),
    )
    runner = InvestigationAgentRunner(
        settings=settings,
        llm_override=ScriptedInvestigationLLM(),
    )
    try:
        res = runner.investigate(
            question=CORE_QUESTION,
            case_id="SR-2026-091",
            actor="planner:ananya",
            thread_id="thr-check5-offline",
        )
        assert res["paused_for_approval"] is False
        called_names = {tc["name"] for tc in res["tool_calls"]}
        assert {"query_supply_graph", "calculate_ap01_coverage", "inspect_supplier_documents"} <= called_names

        ans = res["answer"]
        for expected in ["142,000", "18,500", "7.7", "24,500", "80,000", "Inferred", "Unverified", "Confirmed"]:
            assert expected in ans
        assert res["coverage_snapshot"]["shortage_days_1_to_9"] == 24500.0
        assert len(res["graph_snapshot"]["affected_plants"]) == 3
    finally:
        runner.close()


def test_live_euri_agent_check5_when_enabled(tmp_path: Path) -> None:
    """Optional live EURI integration test (executed when RUN_LIVE_EURI_TESTS=1)."""
    if os.getenv("RUN_LIVE_EURI_TESTS") != "1":
        pytest.skip("Set RUN_LIVE_EURI_TESTS=1 to run live EURI API verification.")

    real_settings = get_settings()
    if not real_settings.has_valid_euri_key():
        pytest.skip("EURI_API_KEY is not configured in .env.")

    live_settings = Settings(
        EURI_API_KEY=real_settings.euri_api_key,
        EURI_BASE_URL=real_settings.euri_base_url,
        EURI_MODEL=real_settings.euri_model,
        LANGCHAIN_TRACING_V2=real_settings.langchain_tracing_v2,
        LANGSMITH_API_KEY=real_settings.langsmith_api_key,
        LANGSMITH_PROJECT=real_settings.langsmith_project,
        LANGSMITH_ENDPOINT=real_settings.langsmith_endpoint,
        SRI_DB_PATH=str(tmp_path / "live_sri.db"),
        AGENT_CHECKPOINT_DB_PATH=str(tmp_path / "live_ckpt.db"),
    )
    runner = InvestigationAgentRunner(settings=live_settings)
    try:
        res = runner.investigate(
            question=CORE_QUESTION,
            case_id="SR-2026-091",
            actor="planner:ananya",
            thread_id="thr-live-euri",
        )
        called_names = {tc["name"] for tc in res["tool_calls"]}
        assert "query_supply_graph" in called_names
        assert "calculate_ap01_coverage" in called_names
        ans = res["answer"]
        assert "142,000" in ans or "142000" in ans
        assert "24,500" in ans or "24500" in ans
        assert "7.7" in ans or "7.68" in ans
    finally:
        runner.close()
