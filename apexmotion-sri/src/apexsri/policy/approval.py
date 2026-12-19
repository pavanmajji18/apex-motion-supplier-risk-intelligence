"""Human-in-the-Loop approval policy gate and state machine (Check 6)."""

from __future__ import annotations

import sqlite3
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from apexsri.common.clock import utc_now_iso
from apexsri.config.settings import PROJECT_ROOT
from apexsri.policy.audit import AuditLogger

APPROVAL_POLICY_VERSION = "approval-policy-v1.0.0"
SCHEMA_FILE = PROJECT_ROOT / "contracts" / "schema.sql"

ALLOWED_ACTION_TYPES = {"switch_supplier", "expedite_shipment"}
NON_HUMAN_ACTOR_TOKENS = {
    "agent",
    "llm",
    "ai",
    "model",
    "system",
    "system_doc",
    "supplier_doc",
    "untrusted_document",
    "auto",
}


class VersionConflictError(ValueError):
    """Raised when optimistic version check fails during approval/rejection."""


@dataclass(frozen=True)
class ActionDraft:
    """Persisted mitigation draft waiting on or decided by a human approver."""

    draft_id: str
    case_id: str
    thread_id: str | None
    action_type: str
    title: str
    target_component: str
    target_supplier: str | None
    quantity: int | None
    rationale: str
    proposed_by: str
    status: str
    version: int
    created_at_utc: str
    decided_by: str | None
    decided_at_utc: str | None
    decision_reason: str | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "draft_id": self.draft_id,
            "case_id": self.case_id,
            "thread_id": self.thread_id,
            "action_type": self.action_type,
            "title": self.title,
            "target_component": self.target_component,
            "target_supplier": self.target_supplier,
            "quantity": self.quantity,
            "rationale": self.rationale,
            "proposed_by": self.proposed_by,
            "status": self.status,
            "version": self.version,
            "created_at_utc": self.created_at_utc,
            "decided_by": self.decided_by,
            "decided_at_utc": self.decided_at_utc,
            "decision_reason": self.decision_reason,
        }


def _row_to_draft(row: sqlite3.Row) -> ActionDraft:
    return ActionDraft(
        draft_id=row["draft_id"],
        case_id=row["case_id"],
        thread_id=row["thread_id"],
        action_type=row["action_type"],
        title=row["title"],
        target_component=row["target_component"],
        target_supplier=row["target_supplier"],
        quantity=row["quantity"],
        rationale=row["rationale"],
        proposed_by=row["proposed_by"],
        status=row["status"],
        version=int(row["version"]),
        created_at_utc=row["created_at_utc"],
        decided_by=row["decided_by"],
        decided_at_utc=row["decided_at_utc"],
        decision_reason=row["decision_reason"],
    )


def _is_human_actor(actor: str) -> bool:
    cleaned = actor.strip().lower()
    if not cleaned:
        return False
    prefix = cleaned.split(":", 1)[0]
    return cleaned not in NON_HUMAN_ACTOR_TOKENS and prefix not in NON_HUMAN_ACTOR_TOKENS


class ApprovalService:
    """Enforces human-only approval, optimistic locking, and audit logging."""

    def __init__(self, db_path: str | Path, audit_logger: AuditLogger) -> None:
        self.db_path = Path(db_path)
        self.audit = audit_logger
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.ensure_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def ensure_schema(self) -> None:
        sql_script = SCHEMA_FILE.read_text(encoding="utf-8")
        with self._connect() as conn:
            conn.executescript(sql_script)

    def create_draft(
        self,
        *,
        case_id: str,
        action_type: str,
        title: str,
        target_component: str,
        target_supplier: str | None = None,
        quantity: int | None = None,
        rationale: str,
        proposed_by: str,
        thread_id: str | None = None,
        tool_versions: dict[str, str] | None = None,
    ) -> ActionDraft:
        """Persist a new action draft in PENDING_APPROVAL state (never auto-executes)."""
        if action_type not in ALLOWED_ACTION_TYPES:
            raise ValueError(f"Unsupported action_type '{action_type}'.")
        if quantity is not None and quantity <= 0:
            raise ValueError("Draft quantity must be greater than zero.")

        draft_id = f"DRF-{uuid.uuid4().hex[:8].upper()}"
        now_utc = utc_now_iso()

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO action_drafts (
                    draft_id, case_id, thread_id, action_type, title,
                    target_component, target_supplier, quantity, rationale,
                    proposed_by, status, version, created_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING_APPROVAL', 1, ?)
                """,
                (
                    draft_id,
                    case_id,
                    thread_id,
                    action_type,
                    title,
                    target_component,
                    target_supplier,
                    quantity,
                    rationale,
                    proposed_by,
                    now_utc,
                ),
            )
            row = conn.execute(
                "SELECT * FROM action_drafts WHERE draft_id = ?",
                (draft_id,),
            ).fetchone()

        draft = _row_to_draft(row)
        versions = dict(tool_versions or {})
        versions.setdefault("approval_policy", APPROVAL_POLICY_VERSION)

        self.audit.record_event(
            case_id=case_id,
            who=proposed_by,
            what=f"ACTION_DRAFT_CREATED:{action_type}",
            inputs={
                "draft_id": draft.draft_id,
                "action_type": action_type,
                "target_component": target_component,
                "target_supplier": target_supplier,
                "quantity": quantity,
                "rationale": rationale,
            },
            tool_versions=versions,
            outcome="PENDING_APPROVAL",
        )
        return draft

    def get_draft(self, draft_id: str) -> ActionDraft:
        """Fetch an action draft by ID or raise KeyError."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM action_drafts WHERE draft_id = ?",
                (draft_id,),
            ).fetchone()
        if row is None:
            raise KeyError(f"Action draft '{draft_id}' not found.")
        return _row_to_draft(row)

    def list_drafts(
        self,
        *,
        case_id: str | None = None,
        status: str | None = None,
    ) -> list[ActionDraft]:
        """List action drafts ordered newest-first."""
        clauses: list[str] = []
        params: list[Any] = []
        if case_id:
            clauses.append("case_id = ?")
            params.append(case_id)
        if status:
            clauses.append("status = ?")
            params.append(status)

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        query = f"SELECT * FROM action_drafts {where} ORDER BY created_at_utc DESC, draft_id DESC"
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [_row_to_draft(r) for r in rows]

    def decide(
        self,
        *,
        draft_id: str,
        decision: str,
        actor: str,
        reason: str = "",
        expected_version: int | None = None,
        tool_versions: dict[str, str] | None = None,
    ) -> ActionDraft:
        """Apply an explicit human approve/reject decision with policy and audit enforcement."""
        draft = self.get_draft(draft_id)
        normalized = decision.strip().lower()
        if normalized not in {"approve", "approved", "reject", "rejected"}:
            raise ValueError("Decision must be 'approve' or 'reject'.")

        versions = dict(tool_versions or {})
        versions.setdefault("approval_policy", APPROVAL_POLICY_VERSION)

        if not _is_human_actor(actor):
            self.audit.record_event(
                case_id=draft.case_id,
                who=actor or "unknown",
                what="UNAUTHORIZED_APPROVAL_ATTEMPT",
                inputs={"draft_id": draft_id, "decision": normalized, "reason": reason},
                tool_versions=versions,
                outcome="DENIED_NON_HUMAN_ACTOR",
            )
            raise PermissionError(
                f"Actor '{actor}' is not authorized to approve or reject action drafts."
            )

        if actor.strip() == draft.proposed_by.strip():
            self.audit.record_event(
                case_id=draft.case_id,
                who=actor,
                what="SELF_APPROVAL_BLOCKED",
                inputs={"draft_id": draft_id, "decision": normalized},
                tool_versions=versions,
                outcome="DENIED_SEPARATION_OF_DUTIES",
            )
            raise PermissionError("Separation of duties violation: proposer cannot approve own draft.")

        if draft.status != "PENDING_APPROVAL":
            raise VersionConflictError(
                f"Draft '{draft_id}' is already in state '{draft.status}'."
            )

        if expected_version is not None and draft.version != expected_version:
            raise VersionConflictError(
                f"Version mismatch for '{draft_id}': expected {expected_version}, got {draft.version}."
            )

        now_utc = utc_now_iso()
        is_approve = normalized in {"approve", "approved"}
        target_status = "APPROVED" if is_approve else "REJECTED"

        with self._connect() as conn:
            cursor = conn.execute(
                """
                UPDATE action_drafts
                SET status = ?,
                    version = version + 1,
                    decided_by = ?,
                    decided_at_utc = ?,
                    decision_reason = ?
                WHERE draft_id = ? AND version = ? AND status = 'PENDING_APPROVAL'
                """,
                (target_status, actor, now_utc, reason, draft_id, draft.version),
            )
            if cursor.rowcount == 0:
                raise VersionConflictError(
                    f"Concurrent modification detected on draft '{draft_id}'."
                )

            if is_approve:
                self.audit.record_event(
                    case_id=draft.case_id,
                    who=actor,
                    what=f"HUMAN_APPROVAL_GRANTED:{draft.action_type}",
                    inputs={
                        "draft_id": draft_id,
                        "expected_version": draft.version,
                        "reason": reason,
                    },
                    tool_versions=versions,
                    outcome="APPROVED",
                    conn=conn,
                )
                # Record simulated sandbox dispatch after human approval
                conn.execute(
                    """
                    UPDATE action_drafts
                    SET status = 'EXECUTED',
                        version = version + 1
                    WHERE draft_id = ?
                    """,
                    (draft_id,),
                )
                self.audit.record_event(
                    case_id=draft.case_id,
                    who=f"executor:{actor}",
                    what=f"ACTION_EXECUTED:{draft.action_type}",
                    inputs={
                        "draft_id": draft_id,
                        "target_component": draft.target_component,
                        "target_supplier": draft.target_supplier,
                        "quantity": draft.quantity,
                        "execution_mode": "sandbox_simulated",
                    },
                    tool_versions=versions,
                    outcome="EXECUTED",
                    conn=conn,
                )
            else:
                self.audit.record_event(
                    case_id=draft.case_id,
                    who=actor,
                    what=f"HUMAN_APPROVAL_REJECTED:{draft.action_type}",
                    inputs={
                        "draft_id": draft_id,
                        "expected_version": draft.version,
                        "reason": reason,
                    },
                    tool_versions=versions,
                    outcome="REJECTED",
                    conn=conn,
                )

            updated_row = conn.execute(
                "SELECT * FROM action_drafts WHERE draft_id = ?",
                (draft_id,),
            ).fetchone()

        return _row_to_draft(updated_row)
