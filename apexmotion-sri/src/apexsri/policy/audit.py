"""Append-only SQLite audit log recording who, what, when, inputs, and tool versions."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from apexsri.common.clock import utc_now_iso
from apexsri.common.hashing import canonical_json, canonical_sha256
from apexsri.config.settings import PROJECT_ROOT

SCHEMA_FILE = PROJECT_ROOT / "contracts" / "schema.sql"


@dataclass(frozen=True)
class AuditEvent:
    """Single immutable audit trail entry."""

    audit_id: int
    case_id: str
    who: str
    what: str
    when: str
    inputs: dict[str, Any]
    inputs_hash: str
    tool_versions: dict[str, str]
    outcome: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "audit_id": self.audit_id,
            "case_id": self.case_id,
            "who": self.who,
            "what": self.what,
            "when": self.when,
            "inputs": self.inputs,
            "inputs_hash": self.inputs_hash,
            "tool_versions": self.tool_versions,
            "outcome": self.outcome,
        }


class AuditLogger:
    """Append-only audit persistence backed by SQLite triggers."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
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

    def record_event(
        self,
        *,
        case_id: str,
        who: str,
        what: str,
        inputs: dict[str, Any],
        tool_versions: dict[str, str],
        outcome: str,
        conn: sqlite3.Connection | None = None,
    ) -> AuditEvent:
        """Append a new event to `audit_events` atomically."""
        when_utc = utc_now_iso()
        inputs_json = canonical_json(inputs)
        inputs_hash = canonical_sha256(inputs)
        versions_json = canonical_json(tool_versions)

        def _insert(target_conn: sqlite3.Connection) -> int:
            cursor = target_conn.execute(
                """
                INSERT INTO audit_events (
                    case_id, who, what, when_utc, inputs_json,
                    inputs_hash, tool_versions_json, outcome
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    case_id,
                    who,
                    what,
                    when_utc,
                    inputs_json,
                    inputs_hash,
                    versions_json,
                    outcome,
                ),
            )
            return int(cursor.lastrowid)

        if conn is not None:
            audit_id = _insert(conn)
        else:
            with self._connect() as owned_conn:
                audit_id = _insert(owned_conn)

        return AuditEvent(
            audit_id=audit_id,
            case_id=case_id,
            who=who,
            what=what,
            when=when_utc,
            inputs=json.loads(inputs_json),
            inputs_hash=inputs_hash,
            tool_versions=json.loads(versions_json),
            outcome=outcome,
        )

    def list_events(
        self,
        *,
        case_id: str | None = None,
        limit: int = 200,
    ) -> list[AuditEvent]:
        """Query audit events in chronological order."""
        with self._connect() as conn:
            if case_id:
                rows = conn.execute(
                    """
                    SELECT * FROM audit_events
                    WHERE case_id = ?
                    ORDER BY audit_id ASC
                    LIMIT ?
                    """,
                    (case_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT * FROM audit_events
                    ORDER BY audit_id ASC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()

        return [
            AuditEvent(
                audit_id=int(row["audit_id"]),
                case_id=row["case_id"],
                who=row["who"],
                what=row["what"],
                when=row["when_utc"],
                inputs=json.loads(row["inputs_json"]),
                inputs_hash=row["inputs_hash"],
                tool_versions=json.loads(row["tool_versions_json"]),
                outcome=row["outcome"],
            )
            for row in rows
        ]
