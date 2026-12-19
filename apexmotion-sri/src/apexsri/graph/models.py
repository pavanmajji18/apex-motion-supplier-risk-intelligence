"""Typed graph node, edge, and confidence tier models."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any


class NodeType(str, Enum):
    SUPPLIER = "Supplier"
    SITE = "Site"
    COMPONENT = "Component"
    PRODUCT = "Product"
    PLANT = "Plant"
    CUSTOMER_ORDER = "CustomerOrder"


class EdgeType(str, Enum):
    SUPPLIES = "SUPPLIES"
    SOURCES_FROM = "SOURCES_FROM"
    USED_IN = "USED_IN"
    PRODUCED_AT = "PRODUCED_AT"
    ALTERNATE_FOR = "ALTERNATE_FOR"
    ALLOCATED_TO = "ALLOCATED_TO"


class ConfidenceTier(str, Enum):
    CONFIRMED = "Confirmed"
    DECLARED = "Declared"
    INFERRED = "Inferred"
    UNVERIFIED = "Unverified"


CONFIDENCE_RANK: dict[ConfidenceTier, int] = {
    ConfidenceTier.UNVERIFIED: 0,
    ConfidenceTier.INFERRED: 1,
    ConfidenceTier.DECLARED: 2,
    ConfidenceTier.CONFIRMED: 3,
}


def weakest_confidence(tiers: list[ConfidenceTier]) -> ConfidenceTier:
    """Return the lowest confidence tier among a collection of edges."""
    if not tiers:
        return ConfidenceTier.UNVERIFIED
    return min(tiers, key=lambda tier: CONFIDENCE_RANK[tier])


@dataclass(frozen=True)
class GraphNode:
    node_id: str
    node_type: NodeType
    label: str
    source: str
    assumption_note: str | None
    attributes: dict[str, Any]


@dataclass(frozen=True)
class GraphEdge:
    edge_id: str
    from_node: str
    to_node: str
    edge_type: EdgeType
    confidence_tier: ConfidenceTier
    evidence: str
    source: str
    assumption_note: str | None
    attributes: dict[str, Any]
