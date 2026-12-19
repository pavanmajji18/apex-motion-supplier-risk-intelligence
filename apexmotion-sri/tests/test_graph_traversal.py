"""Tests for SR-2026-091 seed data and SQLite + NetworkX graph traversal (Checks 2 & 3)."""

from __future__ import annotations

import json

from apexsri.config.settings import PROJECT_ROOT
from apexsri.graph.models import ConfidenceTier, EdgeType, NodeType
from apexsri.graph.store import GraphStore
from apexsri.graph.traversal import GRAPH_TOOL_VERSION, traverse_blast_radius


def test_seed_data_marks_brief_facts_and_assumptions() -> None:
    seed_path = PROJECT_ROOT / "data" / "seed_sr_2026_091.json"
    seed = json.loads(seed_path.read_text(encoding="utf-8"))

    metrics = seed["incident"]["operational_metrics"]
    assert metrics["inventory_units"] == 142_000
    assert metrics["inventory_source"] == "client_brief"
    assert metrics["daily_use_units"] == 18_500
    assert metrics["daily_use_source"] == "client_brief"
    assert metrics["incoming_shipment_units"] == 80_000
    assert metrics["incoming_shipment_arrival_day"] == 9
    assert metrics["incoming_shipment_usable_day"] == 10
    assert metrics["incoming_shipment_source"] == "client_brief"

    for node in seed["nodes"]:
        assert node["source"] in {"client_brief", "assumption"}
        if node["source"] == "assumption":
            assert node.get("assumption_note"), f"Missing assumption_note on {node['node_id']}"

    # Plant assumed daily demands must sum exactly to 18,500
    plant_demand_sum = sum(
        node["attributes"]["assumed_daily_mcu_demand"]
        for node in seed["nodes"]
        if node["node_type"] == "Plant"
    )
    assert plant_demand_sum == 18_500


def test_graph_contains_required_types_and_confidence_tiers(
    seeded_graph_store: GraphStore,
) -> None:
    nodes = seeded_graph_store.load_nodes()
    edges = seeded_graph_store.load_edges()

    present_node_types = {n.node_type for n in nodes}
    assert {
        NodeType.SUPPLIER,
        NodeType.SITE,
        NodeType.COMPONENT,
        NodeType.PRODUCT,
        NodeType.PLANT,
        NodeType.CUSTOMER_ORDER,
    }.issubset(present_node_types)

    present_edge_types = {e.edge_type for e in edges}
    assert {
        EdgeType.SUPPLIES,
        EdgeType.SOURCES_FROM,
        EdgeType.USED_IN,
        EdgeType.PRODUCED_AT,
        EdgeType.ALTERNATE_FOR,
    }.issubset(present_edge_types)

    present_tiers = {e.confidence_tier for e in edges}
    assert {
        ConfidenceTier.CONFIRMED,
        ConfidenceTier.DECLARED,
        ConfidenceTier.INFERRED,
        ConfidenceTier.UNVERIFIED,
    } == present_tiers


def test_nanocore_site_traversal_walks_to_products_plants_and_orders(
    seeded_graph_store: GraphStore,
) -> None:
    digraph = seeded_graph_store.load_digraph()
    result = traverse_blast_radius(digraph, start_site_id="SITE-NC-FAB2")

    assert result["tool_version"] == GRAPH_TOOL_VERSION
    assert result["start_site"]["node_id"] == "SITE-NC-FAB2"

    component_labels = {c["label"] for c in result["affected_components"]}
    assert component_labels == {"MCU-X91"}

    product_labels = {p["label"] for p in result["affected_products"]}
    assert product_labels == {"Battery ECU", "Motor Controller", "Power-Management Unit"}

    plant_labels = {p["label"] for p in result["affected_plants"]}
    assert plant_labels == {"Bengaluru", "Pune", "Munich"}

    order_ids = {o["node_id"] for o in result["affected_customer_orders"]}
    assert len(order_ids) >= 3
    assert "ORD-2026-4101" in order_ids

    assert len(result["sources_from_links"]) >= 1
    assert len(result["alternate_options"]) >= 1
    assert len(result["uncertain_links"]) >= 1
    assert result["overall_weakest_confidence_tier"] == ConfidenceTier.UNVERIFIED.value
    assert len(result["paths_to_orders"]) >= 4
