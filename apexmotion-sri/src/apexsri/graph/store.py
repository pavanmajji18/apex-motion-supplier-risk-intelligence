"""SQLite graph persistence and NetworkX DiGraph loader."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

import networkx as nx

from apexsri.config.settings import PROJECT_ROOT
from apexsri.graph.models import ConfidenceTier, EdgeType, GraphEdge, GraphNode, NodeType

SCHEMA_FILE = PROJECT_ROOT / "contracts" / "schema.sql"


class GraphStore:
    """Manages SQLite graph tables and builds a NetworkX DiGraph projection."""

    def __init__(self, db_path: str | Path, seed_path: str | Path | None = None) -> None:
        self.db_path = Path(db_path)
        self.seed_path = Path(seed_path) if seed_path is not None else (
            PROJECT_ROOT / "data" / "seed_sr_2026_091.json"
        )
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.ensure_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def ensure_schema(self) -> None:
        """Apply contracts/schema.sql idempotently."""
        sql_script = SCHEMA_FILE.read_text(encoding="utf-8")
        with self._connect() as conn:
            conn.executescript(sql_script)

    def ensure_seeded(self, *, reset: bool = False) -> dict[str, Any]:
        """Load seed_sr_2026_091.json into SQLite when empty or when reset=True."""
        payload = json.loads(self.seed_path.read_text(encoding="utf-8"))
        with self._connect() as conn:
            count = conn.execute("SELECT COUNT(*) FROM graph_nodes").fetchone()[0]
            if count > 0 and not reset:
                return payload

            conn.execute("DELETE FROM graph_edges")
            conn.execute("DELETE FROM graph_nodes")

            for node in payload["nodes"]:
                conn.execute(
                    """
                    INSERT INTO graph_nodes (
                        node_id, node_type, label, source, assumption_note, attributes_json
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        node["node_id"],
                        NodeType(node["node_type"]).value,
                        node["label"],
                        node["source"],
                        node.get("assumption_note"),
                        json.dumps(node.get("attributes", {}), ensure_ascii=True),
                    ),
                )

            for edge in payload["edges"]:
                conn.execute(
                    """
                    INSERT INTO graph_edges (
                        edge_id, from_node, to_node, edge_type, confidence_tier,
                        evidence, source, assumption_note, attributes_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        edge["edge_id"],
                        edge["from_node"],
                        edge["to_node"],
                        EdgeType(edge["edge_type"]).value,
                        ConfidenceTier(edge["confidence_tier"]).value,
                        edge["evidence"],
                        edge["source"],
                        edge.get("assumption_note"),
                        json.dumps(edge.get("attributes", {}), ensure_ascii=True),
                    ),
                )
        return payload

    def load_seed_metadata(self) -> dict[str, Any]:
        """Return incident metadata and operational numbers from the seed JSON."""
        return json.loads(self.seed_path.read_text(encoding="utf-8"))

    def load_nodes(self) -> list[GraphNode]:
        """Read all graph nodes from SQLite."""
        self.ensure_seeded()
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM graph_nodes ORDER BY node_id").fetchall()
        return [
            GraphNode(
                node_id=row["node_id"],
                node_type=NodeType(row["node_type"]),
                label=row["label"],
                source=row["source"],
                assumption_note=row["assumption_note"],
                attributes=json.loads(row["attributes_json"]),
            )
            for row in rows
        ]

    def load_edges(self) -> list[GraphEdge]:
        """Read all graph edges from SQLite."""
        self.ensure_seeded()
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM graph_edges ORDER BY edge_id").fetchall()
        return [
            GraphEdge(
                edge_id=row["edge_id"],
                from_node=row["from_node"],
                to_node=row["to_node"],
                edge_type=EdgeType(row["edge_type"]),
                confidence_tier=ConfidenceTier(row["confidence_tier"]),
                evidence=row["evidence"],
                source=row["source"],
                assumption_note=row["assumption_note"],
                attributes=json.loads(row["attributes_json"]),
            )
            for row in rows
        ]

    def load_digraph(self) -> nx.DiGraph:
        """Build a NetworkX DiGraph backed by the persisted SQLite graph tables."""
        self.ensure_seeded()
        graph = nx.DiGraph()
        for node in self.load_nodes():
            graph.add_node(
                node.node_id,
                node_id=node.node_id,
                node_type=node.node_type.value,
                label=node.label,
                source=node.source,
                assumption_note=node.assumption_note,
                attributes=node.attributes,
            )
        for edge in self.load_edges():
            graph.add_edge(
                edge.from_node,
                edge.to_node,
                edge_id=edge.edge_id,
                edge_type=edge.edge_type.value,
                confidence_tier=edge.confidence_tier.value,
                evidence=edge.evidence,
                source=edge.source,
                assumption_note=edge.assumption_note,
                attributes=edge.attributes,
            )
        return graph
