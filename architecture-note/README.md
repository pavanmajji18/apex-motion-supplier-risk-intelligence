# ApexMotion Supplier Risk Intelligence — Architecture Note (Incident `SR-2026-091`)

## Deliverables

| Deliverable | File | Description |
| :--- | :--- | :--- |
| **Architecture Note PDF** | [`ApexMotion_NanoCore_Architecture_Note.pdf`](./ApexMotion_NanoCore_Architecture_Note.pdf) | Verified 1-page architecture brief & data-flow diagram (`SR-2026-091`) |
| **Updated One-Page Resume PDF** | [`Pavan_Kumar_Majji_One_Page_Resume.pdf`](./Pavan_Kumar_Majji_One_Page_Resume.pdf) | Verified 1-page AI Engineer & FDE resume (privacy-safe for public GitHub) |

## Pod Discussion Component

In the pod discussion, I will explain the deterministic Decimal AP-01 coverage engine and how it pairs with the LangGraph human-only approval gate and append-only SQLite audit log to eliminate LLM arithmetic hallucination on Incident SR-2026-091.

---

## Incident Context (`SR-2026-091`)

- **Trigger:** External alert of a facility fire at **NanoCore Semiconductor**, an indirect Tier-2 supplier absent from direct ERP supplier master tables, impacting component **`MCU-X91`** across **Bengaluru**, **Pune**, and **Munich** plants (*Battery ECU*, *Motor Controller*, *Power-Management Unit*).
- **Deterministic Coverage (`AP-01`):** `142,000` units on hand at `18,500` units/day burn = **`7.7` days cover** (`7.675676` exact, exhausting Day 8). With `80,000` units arriving Day 9 (usable Day 10), Days 1–9 face a **`24,500`-unit shortfall** (`1.32` uncovered days).

---

## End-to-End Architecture & Data Flow

```mermaid
flowchart LR
    subgraph B1["Boundary 1: Untrusted Input"]
        ING["1. Ingestion<br/>8 Enterprise Sources<br/>(ERP, Procurement, Quality, Contracts,<br/>WMS, TMS, Intel Feeds, Email)"]
    end

    subgraph B2["Boundary 2: Governed Data & Deterministic Core"]
        ER["2. Entity Resolution<br/>Canonical IDs + Ambiguity Gate<br/>(SUP-NANOCORE, MCU-X91)"]
        SG["3. Supplier Graph + Tiers<br/>SQLite + NetworkX DiGraph<br/>Confirmed | Declared | Inferred | Unverified"]
        CE["4. Coverage Engine (AP-01)<br/>Pure Python Decimal Math<br/>7.7d Cover · 24,500 Short (D1-9)"]
    end

    subgraph B3["Boundary 3: Typed Agent Harness"]
        AG["5. LangGraph Agents<br/>StateGraph + SqliteSaver + EURI + LangSmith<br/>Read-Only Tools + Injection Guardrails"]
    end

    subgraph B4["Boundary 4: Human Gate"]
        HA["6. Human Approval<br/>LangGraph interrupt() + SoD + Version Check<br/>Approves / Rejects Action Drafts"]
        UI["Operator Console & ERP Gate<br/>FastAPI / Streamlit (ERP Writes Disabled v0.1)"]
    end

    AUD["7. Append-Only Audit Log — SQLite audit_events + BEFORE UPDATE / DELETE Triggers<br/>(who · what · when UTC · inputs_hash · tool_versions · outcome)"]

    ING -->|Schema check & quarantine| ER
    ER -->|Canonical path entities| SG
    ER -->|Governed stock & demand| CE
    SG -->|Blast radius + tiers| AG
    CE -->|Exact AP-01 figures| AG
    AG -->|PENDING_APPROVAL draft| HA
    HA -->|Explicit human sign-off| UI

    ING -.-> AUD
    ER -.-> AUD
    CE -.-> AUD
    AG -.-> AUD
    HA -.-> AUD
```

---

## Component Breakdown

| Component | Responsibility | Input → Output Contract |
| :--- | :--- | :--- |
| **1. Ingestion** | Connects 8 enterprise systems; validates schemas, hashes payloads, and quarantines untrusted content. | Raw feeds/files → Validated records & delimited `[UNTRUSTED_DOCUMENT_DATA]` payloads |
| **2. Entity Resolution** | Normalizes supplier, site, part, and plant IDs while preserving unresolved Tier-1 links as `needs_evidence`. | Source aliases/keys → Canonical entity IDs (`SUP-NANOCORE`, `MCU-X91`) or steward review |
| **3. Supplier Graph** | SQLite + NetworkX `DiGraph` executing cycle-safe BFS traversal with 4 edge confidence tiers (`Confirmed`, `Declared`, `Inferred`, `Unverified`). | Start site (`SITE-NC-FAB2`) → Products, plants, orders, `ALTERNATE_FOR` options, weakest tier |
| **4. Coverage Engine** | Pure Python `decimal.Decimal` (`AP-01`) module with zero DB, HTTP, or LLM I/O. | `142,000` stock, `18,500/day`, `80,000` Day 10 → `7.7d` cover, `24,500` short (Days 1–9) |
| **5. Agents** | LangGraph `StateGraph` + `SqliteSaver` on EURI API with LangSmith tracing and prompt-injection guardrails. | Query + read-only tool outputs → Grounded brief or `PENDING_APPROVAL` action drafts |
| **6. Human Approval** | LangGraph `interrupt()` + `ApprovalService` enforcing human-only approvers, separation of duties, and version checks. | Paused draft + human decision → `APPROVED` / `REJECTED` state (ERP writes disabled in v0.1) |
| **7. Audit Log** | Append-only SQLite `audit_events` ledger guarded by `BEFORE UPDATE` and `BEFORE DELETE` triggers. | Every workflow event → Immutable record (`who`, `what`, `when`, `inputs_hash`, `tool_versions`, `outcome`) |

---

## Three Design Choices & Why

1. **Deterministic Coverage Engine (`Decimal` code, never the LLM):** Eliminates LLM arithmetic hallucination on high-stakes shortage figures (`24,500` units, `7.7` days cover) and guarantees reproducible numbers.
2. **Confidence-Tiered Supplier Graph (`Confirmed` → `Unverified`):** Separates verified ERP/BOM relationships from inferred Tier-2 hypotheses so unverified links surface explicitly and never trigger automated sourcing actions.
3. **Human-Only Approval Gate (`interrupt()`) + Append-Only Audit Log:** Blocks autonomous ERP writes and prompt-injected self-approvals while preserving a tamper-resistant decision trail for every incident.
