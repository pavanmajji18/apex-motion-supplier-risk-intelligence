-- Reference relational & graph schema for ApexMotion SRI vertical slice (SQLite)

CREATE TABLE IF NOT EXISTS graph_nodes (
    node_id TEXT PRIMARY KEY,
    node_type TEXT NOT NULL CHECK (
        node_type IN ('Supplier', 'Site', 'Component', 'Product', 'Plant', 'CustomerOrder')
    ),
    label TEXT NOT NULL,
    source TEXT NOT NULL CHECK (source IN ('client_brief', 'assumption')),
    assumption_note TEXT,
    attributes_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS graph_edges (
    edge_id TEXT PRIMARY KEY,
    from_node TEXT NOT NULL,
    to_node TEXT NOT NULL,
    edge_type TEXT NOT NULL CHECK (
        edge_type IN (
            'SUPPLIES',
            'SOURCES_FROM',
            'USED_IN',
            'PRODUCED_AT',
            'ALTERNATE_FOR',
            'ALLOCATED_TO'
        )
    ),
    confidence_tier TEXT NOT NULL CHECK (
        confidence_tier IN ('Confirmed', 'Declared', 'Inferred', 'Unverified')
    ),
    evidence TEXT NOT NULL,
    source TEXT NOT NULL CHECK (source IN ('client_brief', 'assumption')),
    assumption_note TEXT,
    attributes_json TEXT NOT NULL,
    FOREIGN KEY (from_node) REFERENCES graph_nodes(node_id),
    FOREIGN KEY (to_node) REFERENCES graph_nodes(node_id)
);

CREATE INDEX IF NOT EXISTS idx_graph_edges_from ON graph_edges(from_node);
CREATE INDEX IF NOT EXISTS idx_graph_edges_to ON graph_edges(to_node);

CREATE TABLE IF NOT EXISTS action_drafts (
    draft_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL,
    thread_id TEXT,
    action_type TEXT NOT NULL CHECK (
        action_type IN ('switch_supplier', 'expedite_shipment')
    ),
    title TEXT NOT NULL,
    target_component TEXT NOT NULL,
    target_supplier TEXT,
    quantity INTEGER,
    rationale TEXT NOT NULL,
    proposed_by TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('PENDING_APPROVAL', 'APPROVED', 'REJECTED', 'EXECUTED')
    ),
    version INTEGER NOT NULL DEFAULT 1,
    created_at_utc TEXT NOT NULL,
    decided_by TEXT,
    decided_at_utc TEXT,
    decision_reason TEXT
);

CREATE TABLE IF NOT EXISTS audit_events (
    audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id TEXT NOT NULL,
    who TEXT NOT NULL,
    what TEXT NOT NULL,
    when_utc TEXT NOT NULL,
    inputs_json TEXT NOT NULL,
    inputs_hash TEXT NOT NULL,
    tool_versions_json TEXT NOT NULL,
    outcome TEXT NOT NULL
);

-- Enforce append-only immutability on audit_events
CREATE TRIGGER IF NOT EXISTS trg_audit_no_update
BEFORE UPDATE ON audit_events
BEGIN
    SELECT RAISE(ABORT, 'audit_events is append-only: updates are forbidden');
END;

CREATE TRIGGER IF NOT EXISTS trg_audit_no_delete
BEFORE DELETE ON audit_events
BEGIN
    SELECT RAISE(ABORT, 'audit_events is append-only: deletes are forbidden');
END;
