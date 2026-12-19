"""Deterministic supply graph blast-radius traversal using NetworkX DiGraph."""

from __future__ import annotations

from collections import deque
from typing import Any

import networkx as nx

from apexsri.graph.models import ConfidenceTier, EdgeType, NodeType, weakest_confidence

GRAPH_TOOL_VERSION = "graph-traversal-v1.0.0"

DOWNSTREAM_EDGE_TYPES = {
    EdgeType.SUPPLIES.value,
    EdgeType.USED_IN.value,
    EdgeType.PRODUCED_AT.value,
    EdgeType.ALLOCATED_TO.value,
}


def _serialize_node(graph: nx.DiGraph, node_id: str) -> dict[str, Any]:
    data = graph.nodes[node_id]
    return {
        "node_id": node_id,
        "node_type": data["node_type"],
        "label": data["label"],
        "source": data["source"],
        "assumption_note": data.get("assumption_note"),
        "attributes": data.get("attributes", {}),
    }


def _serialize_edge(graph: nx.DiGraph, u: str, v: str) -> dict[str, Any]:
    data = graph.edges[u, v]
    return {
        "edge_id": data["edge_id"],
        "from_node": u,
        "from_label": graph.nodes[u]["label"],
        "to_node": v,
        "to_label": graph.nodes[v]["label"],
        "edge_type": data["edge_type"],
        "confidence_tier": data["confidence_tier"],
        "evidence": data["evidence"],
        "source": data["source"],
        "assumption_note": data.get("assumption_note"),
    }


def traverse_blast_radius(
    graph: nx.DiGraph,
    start_site_id: str = "SITE-NC-FAB2",
    max_depth: int = 8,
) -> dict[str, Any]:
    """Walk deterministically from a disrupted supplier site to orders and alternates.

    Follows downstream edges (`SUPPLIES`, `USED_IN`, `PRODUCED_AT`, `ALLOCATED_TO`)
    with explicit cycle guards and records every edge's `confidence_tier` and
    evidence source, plus `SOURCES_FROM` and `ALTERNATE_FOR` links.
    """
    if start_site_id not in graph:
        raise ValueError(f"Start node '{start_site_id}' was not found in the supply graph.")

    # BFS with explicit visited-on-path tracking prevents cycles and collects full paths.
    queue: deque[tuple[str, list[str], list[dict[str, Any]]]] = deque(
        [(start_site_id, [start_site_id], [])]
    )
    visited_nodes: set[str] = {start_site_id}
    traversed_edges: dict[str, dict[str, Any]] = {}
    end_to_end_paths: list[dict[str, Any]] = []

    while queue:
        current, node_path, edge_path = queue.popleft()
        if len(edge_path) >= max_depth:
            continue

        outgoing_downstream = [
            (current, nbr, graph.edges[current, nbr])
            for nbr in sorted(graph.successors(current))
            if graph.edges[current, nbr]["edge_type"] in DOWNSTREAM_EDGE_TYPES
            and nbr not in node_path
        ]

        if not outgoing_downstream and edge_path:
            tiers = [ConfidenceTier(e["confidence_tier"]) for e in edge_path]
            end_to_end_paths.append(
                {
                    "terminal_node": _serialize_node(graph, current),
                    "weakest_confidence_tier": weakest_confidence(tiers).value,
                    "hops": edge_path,
                }
            )
            continue

        for u, v, _ in outgoing_downstream:
            visited_nodes.add(v)
            edge_info = _serialize_edge(graph, u, v)
            traversed_edges[edge_info["edge_id"]] = edge_info
            queue.append((v, [*node_path, v], [*edge_path, edge_info]))

    # Collect SOURCES_FROM edges referencing visited nodes (upstream verification context)
    sources_from_edges: list[dict[str, Any]] = []
    for u, v, data in sorted(graph.edges(data=True), key=lambda item: item[2]["edge_id"]):
        if data["edge_type"] == EdgeType.SOURCES_FROM.value and (
            u in visited_nodes or v in visited_nodes
        ):
            edge_info = _serialize_edge(graph, u, v)
            sources_from_edges.append(edge_info)
            traversed_edges[edge_info["edge_id"]] = edge_info

    # Collect ALTERNATE_FOR edges targeting any impacted component or supplier
    alternate_options: list[dict[str, Any]] = []
    for u, v, data in sorted(graph.edges(data=True), key=lambda item: item[2]["edge_id"]):
        if data["edge_type"] == EdgeType.ALTERNATE_FOR.value and v in visited_nodes:
            alt_edge = _serialize_edge(graph, u, v)
            traversed_edges[alt_edge["edge_id"]] = alt_edge
            # Find suppliers supplying the alternate node `u` (if `u` is a component)
            supplying_alternates = [
                {
                    "supplier": _serialize_node(graph, sup),
                    "edge": _serialize_edge(graph, sup, u),
                }
                for sup in sorted(graph.predecessors(u))
                if graph.nodes[sup]["node_type"] == NodeType.SUPPLIER.value
            ]
            alternate_options.append(
                {
                    "alternate_node": _serialize_node(graph, u),
                    "replaces_node": _serialize_node(graph, v),
                    "alternate_edge": alt_edge,
                    "supplying_alternates": supplying_alternates,
                }
            )

    nodes_by_type: dict[str, list[dict[str, Any]]] = {
        nt.value: [] for nt in NodeType
    }
    for node_id in sorted(visited_nodes):
        node_dict = _serialize_node(graph, node_id)
        nodes_by_type[node_dict["node_type"]].append(node_dict)

    # Also include NanoCore Supplier node if it points into start_site_id
    for pred in sorted(graph.predecessors(start_site_id)):
        if graph.nodes[pred]["node_type"] == NodeType.SUPPLIER.value:
            pred_dict = _serialize_node(graph, pred)
            if pred_dict not in nodes_by_type[NodeType.SUPPLIER.value]:
                nodes_by_type[NodeType.SUPPLIER.value].append(pred_dict)
            sup_edge = _serialize_edge(graph, pred, start_site_id)
            traversed_edges[sup_edge["edge_id"]] = sup_edge

    all_edges = sorted(traversed_edges.values(), key=lambda e: e["edge_id"])
    all_tiers = [ConfidenceTier(e["confidence_tier"]) for e in all_edges]
    uncertain_links = [
        e for e in all_edges if e["confidence_tier"] != ConfidenceTier.CONFIRMED.value
    ]

    return {
        "tool_version": GRAPH_TOOL_VERSION,
        "start_site": _serialize_node(graph, start_site_id),
        "overall_weakest_confidence_tier": weakest_confidence(all_tiers).value,
        "nodes_by_type": nodes_by_type,
        "affected_suppliers": nodes_by_type[NodeType.SUPPLIER.value],
        "affected_components": nodes_by_type[NodeType.COMPONENT.value],
        "affected_products": nodes_by_type[NodeType.PRODUCT.value],
        "affected_plants": nodes_by_type[NodeType.PLANT.value],
        "affected_customer_orders": nodes_by_type[NodeType.CUSTOMER_ORDER.value],
        "sources_from_links": sources_from_edges,
        "alternate_options": alternate_options,
        "uncertain_links": uncertain_links,
        "paths_to_orders": end_to_end_paths,
        "edges_traversed": all_edges,
    }
