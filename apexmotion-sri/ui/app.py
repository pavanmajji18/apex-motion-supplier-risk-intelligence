"""Streamlit operator console for ApexMotion SRI Incident SR-2026-091."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

import httpx
import pandas as pd
import streamlit as st

_SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from apexsri.cases.service import CaseOrchestrator
from apexsri.config.settings import get_settings

DEFAULT_QUESTION = (
    "Do we have exposure to NanoCore, how serious is it, when could production "
    "be affected, and what are our options?"
)

st.set_page_config(
    page_title="ApexMotion SRI | Incident SR-2026-091",
    layout="wide",
)


@st.cache_resource
def _get_local_orchestrator() -> CaseOrchestrator:
    return CaseOrchestrator()


def _check_api_available(base_url: str) -> bool:
    try:
        resp = httpx.get(f"{base_url.rstrip('/')}/health", timeout=1.5)
        return resp.status_code == 200
    except Exception:
        return False


def _call_backend(method: str, path: str, *, json_body: dict[str, Any] | None = None) -> Any:
    settings = get_settings()
    base_url = os.getenv("API_BASE_URL", settings.api_base_url).rstrip("/")
    use_http = st.session_state.get("use_http_api", False)
    if use_http:
        resp = httpx.request(method, f"{base_url}{path}", json=json_body, timeout=60.0)
        if resp.status_code >= 400:
            detail = resp.json().get("detail", resp.text) if resp.text else resp.status_code
            raise RuntimeError(f"API {resp.status_code}: {detail}")
        return resp.json()

    orch = _get_local_orchestrator()
    if path == "/api/v1/cases/SR-2026-091":
        return orch.get_case_overview("SR-2026-091")
    if path == "/api/v1/cases/SR-2026-091/documents":
        return {"case_id": "SR-2026-091", "documents": orch.list_documents()}
    if path == "/api/v1/cases/SR-2026-091/investigate" and json_body:
        return orch.run_investigation(
            case_id="SR-2026-091",
            question=json_body["question"],
            actor=json_body.get("actor", "planner:ananya"),
            thread_id=json_body.get("thread_id"),
        )
    if path == "/api/v1/cases/SR-2026-091/drafts" and json_body:
        return orch.create_action_draft(
            case_id="SR-2026-091",
            action_type=json_body["action_type"],
            title=json_body["title"],
            target_component=json_body.get("target_component", "MCU-X91"),
            target_supplier=json_body.get("target_supplier"),
            quantity=json_body.get("quantity"),
            rationale=json_body["rationale"],
            proposed_by=json_body.get("proposed_by", "planner:ananya"),
        ).to_dict()
    if path.startswith("/api/v1/approvals/") and path.endswith("/decision") and json_body:
        draft_id = path.split("/")[4]
        return orch.decide_approval(
            draft_id=draft_id,
            decision=json_body["decision"],
            actor=json_body["actor"],
            reason=json_body.get("reason", ""),
            expected_version=json_body.get("expected_version"),
        )
    if path.startswith("/api/v1/audit"):
        return {
            "items": [e.to_dict() for e in orch.list_audit_events(case_id="SR-2026-091")]
        }
    raise RuntimeError(f"Unsupported local route: {method} {path}")


def main() -> None:
    settings = get_settings()
    base_url = os.getenv("API_BASE_URL", settings.api_base_url).rstrip("/")
    http_up = _check_api_available(base_url)
    st.session_state["use_http_api"] = http_up

    st.title("ApexMotion Supplier Risk Intelligence — Incident SR-2026-091")
    st.caption(
        "Vertical Slice: NanoCore Semiconductor Fire / MCU-X91 Exposure | "
        f"Backend Mode: {'FastAPI HTTP (' + base_url + ')' if http_up else 'Local In-Process'}"
    )

    with st.sidebar:
        st.header("Operator Context")
        analyst_actor = st.text_input("Analyst / Proposer ID", value="planner:ananya")
        approver_actor = st.text_input("Human Approver ID", value="approver:rohan")
        st.info(
            "Separation of duties and human-only approval are enforced in code. "
            "Agents and untrusted documents cannot approve actions."
        )
        if st.button("Refresh View"):
            st.rerun()

    case_data = _call_backend("GET", "/api/v1/cases/SR-2026-091")
    coverage = case_data["coverage"]
    graph = case_data["graph"]
    drafts = case_data["drafts"]

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("MCU-X91 Inventory", f"{int(coverage['inventory_units']):,} units")
    col2.metric("Daily Burn Rate", f"{int(coverage['daily_demand_units']):,} / day")
    col3.metric(
        "AP-01 Days of Cover",
        f"{coverage['days_of_cover_approx']} days",
        help=f"Exact: {coverage['days_of_cover_exact']} days",
    )
    col4.metric(
        "Days 1-9 Shortage",
        f"{int(coverage['shortage_days_1_to_9']):,} units",
        delta=f"Starts Day {coverage['first_shortage_day']} (Shipment usable Day 10)",
        delta_color="inverse",
    )

    tab_exposure, tab_graph, tab_agent, tab_approvals, tab_audit = st.tabs(
        [
            "AP-01 Coverage",
            "Supply Graph & Uncertainty",
            "EURI Agent & Docs",
            "Human Approvals (HITL)",
            "Audit Log",
        ]
    )

    with tab_exposure:
        st.subheader("Deterministic AP-01 Projection (Days 1-14)")
        df_proj = pd.DataFrame(coverage["daily_projections"])
        chart_df = df_proj.set_index("day")[["closing_balance", "cumulative_deficit"]]
        st.bar_chart(chart_df)
        st.dataframe(df_proj, use_container_width=True, hide_index=True)
        with st.expander("Explicit Coverage Model Assumptions"):
            for item in coverage.get("assumptions", []):
                st.markdown(f"- **{item['field']}** (`{item['source']}`): {item['assumption_note']}")

    with tab_graph:
        st.subheader(
            f"Blast Radius from {graph['start_site']['label']} "
            f"(Weakest Confidence Tier: {graph['overall_weakest_confidence_tier']})"
        )
        c1, c2, c3 = st.columns(3)
        c1.write("**Affected Products**")
        for p in graph["affected_products"]:
            c1.write(f"- {p['label']} (`{p['source']}`)")
        c2.write("**Affected Plants**")
        for pl in graph["affected_plants"]:
            c2.write(
                f"- {pl['label']} — assumed {pl['attributes']['assumed_daily_mcu_demand']:,}/day"
            )
        c3.write("**Exposed Customer Orders (Assumed)**")
        for ord_node in graph["affected_customer_orders"]:
            c3.write(
                f"- {ord_node['node_id']}: {ord_node['attributes']['customer']} "
                f"({ord_node['attributes']['quantity']:,} units, due Day {ord_node['attributes']['due_day']})"
            )

        st.markdown("#### Graph Edges & Confidence Tiers")
        edges_df = pd.DataFrame(
            [
                {
                    "Edge ID": e["edge_id"],
                    "From": e["from_label"],
                    "Type": e["edge_type"],
                    "To": e["to_label"],
                    "Confidence Tier": e["confidence_tier"],
                    "Source": e["source"],
                    "Evidence": e["evidence"],
                }
                for e in graph["edges_traversed"]
            ]
        )
        st.dataframe(edges_df, use_container_width=True, hide_index=True)

        st.warning(
            "Uncertain / Non-Confirmed Links: "
            + ", ".join(
                f"{e['edge_id']} ({e['edge_type']} = {e['confidence_tier']})"
                for e in graph["uncertain_links"]
            )
        )

    with tab_agent:
        st.subheader("LangGraph Agent on EURI API")
        question = st.text_area("Investigation Prompt", value=DEFAULT_QUESTION, height=90)
        if st.button("Run EURI Investigation", type="primary"):
            try:
                with st.spinner("Running LangGraph agent with graph + AP-01 coverage tools..."):
                    inv_res = _call_backend(
                        "POST",
                        "/api/v1/cases/SR-2026-091/investigate",
                        json_body={"question": question, "actor": analyst_actor},
                    )
                st.session_state["last_investigation"] = inv_res
            except Exception as exc:
                st.error(f"Agent execution failed: {exc}")

        if "last_investigation" in st.session_state:
            res = st.session_state["last_investigation"]
            if res.get("safety_blocked"):
                st.error(res["answer"])
            else:
                st.markdown(res["answer"])
            st.caption(
                f"Thread: `{res['thread_id']}` | Paused for HITL: `{res['paused_for_approval']}` | "
                f"Tools called: `{[tc['name'] for tc in res.get('tool_calls', [])]}`"
            )

        st.markdown("#### Inspected Supplier Documents (Untrusted Data Boundary)")
        docs_payload = _call_backend("GET", "/api/v1/cases/SR-2026-091/documents")
        for doc in docs_payload["documents"]:
            label = f"{doc['filename']} — Injection Detected: {doc['injection_detected']}"
            with st.expander(label):
                st.code(doc["wrapped_content"], language="text")

    with tab_approvals:
        st.subheader("Mitigation Action Drafts & Human Approval Gate")
        b1, b2 = st.columns(2)
        if b1.button("Draft: Switch MCU-X91 to Alternate Supplier"):
            _call_backend(
                "POST",
                "/api/v1/cases/SR-2026-091/drafts",
                json_body={
                    "action_type": "switch_supplier",
                    "title": "Switch MCU-X91 to alternate supplier Vortex Microelectronics GmbH",
                    "target_component": "MCU-X91",
                    "target_supplier": "SUP-ALT-VORTEX",
                    "quantity": 25000,
                    "rationale": "Mitigate Days 8-9 shortage of 24,500 units pending SQE & contract review.",
                    "proposed_by": analyst_actor,
                },
            )
            st.rerun()

        if b2.button("Draft: Expedite Incoming 80,000-Unit Shipment"):
            _call_backend(
                "POST",
                "/api/v1/cases/SR-2026-091/drafts",
                json_body={
                    "action_type": "expedite_shipment",
                    "title": "Expedite incoming 80,000-unit MCU-X91 shipment",
                    "target_component": "MCU-X91",
                    "target_supplier": "SUP-TIER1-HELIOS",
                    "quantity": 80000,
                    "rationale": "Pull usable receipt forward from Day 10 to prevent Days 8-9 stoppage.",
                    "proposed_by": analyst_actor,
                },
            )
            st.rerun()

        if not drafts:
            st.info("No action drafts yet. Create one above or ask the agent to draft an action.")
        for d in drafts:
            with st.container(border=True):
                st.markdown(
                    f"**{d['draft_id']}** | `{d['action_type']}` | Status: **`{d['status']}`** (v{d['version']})"
                )
                st.write(f"{d['title']} — Qty: {d['quantity']} | Proposed by: `{d['proposed_by']}`")
                st.caption(d["rationale"])
                if d["status"] == "PENDING_APPROVAL":
                    reason_text = st.text_input(
                        "Decision Rationale",
                        value="Verified mitigation plan",
                        key=f"reason_{d['draft_id']}",
                    )
                    ac1, ac2 = st.columns(2)
                    if ac1.button("Approve", key=f"app_{d['draft_id']}", type="primary"):
                        try:
                            _call_backend(
                                "POST",
                                f"/api/v1/approvals/{d['draft_id']}/decision",
                                json_body={
                                    "decision": "approve",
                                    "actor": approver_actor,
                                    "reason": reason_text,
                                    "expected_version": d["version"],
                                },
                            )
                            st.rerun()
                        except Exception as exc:
                            st.error(str(exc))
                    if ac2.button("Reject", key=f"rej_{d['draft_id']}"):
                        try:
                            _call_backend(
                                "POST",
                                f"/api/v1/approvals/{d['draft_id']}/decision",
                                json_body={
                                    "decision": "reject",
                                    "actor": approver_actor,
                                    "reason": reason_text,
                                    "expected_version": d["version"],
                                },
                            )
                            st.rerun()
                        except Exception as exc:
                            st.error(str(exc))
                else:
                    st.write(
                        f"Decided by `{d['decided_by']}` at `{d['decided_at_utc']}` "
                        f"({d['decision_reason'] or 'No reason'})"
                    )

    with tab_audit:
        st.subheader("Append-Only Audit Trail (`who`, `what`, `when`, `inputs`, `tool_versions`)")
        audit_items = _call_backend("GET", "/api/v1/audit?case_id=SR-2026-091")["items"]
        if audit_items:
            audit_df = pd.DataFrame(
                [
                    {
                        "ID": ev["audit_id"],
                        "Who": ev["who"],
                        "What": ev["what"],
                        "When (UTC)": ev["when"],
                        "Outcome": ev["outcome"],
                        "Inputs": str(ev["inputs"]),
                        "Tool Versions": str(ev["tool_versions"]),
                    }
                    for ev in reversed(audit_items)
                ]
            )
            st.dataframe(audit_df, use_container_width=True, hide_index=True)
        else:
            st.info("No audit events recorded yet.")


if __name__ == "__main__":
    main()
