# Apex Motion Supplier Risk Intelligence — Client Requirements Analysis

| Document Metadata | Details |
| :--- | :--- |
| **Document Title** | Client Requirements Analysis — Supplier Risk Intelligence & Response Platform |
| **Client** | ApexMotion Global Manufacturing Ltd. ("Apex Motion") |
| **Audience / Sponsor** | VP of Global Supply Chain |
| **Status** | Pre-Design Discovery / Release 0.1.0 Scope (Working Baseline v0.1) |
| **Source Baseline** | Client Brief (5 December 2026) and Discovery Pack `AM-SRI-01` through `AM-SRI-18` (6 December 2026) |

> **Pre-Design Notice:** This document captures business requirements, data-to-evidence boundaries, worked incident exposure, decision ownership, and success criteria **before** enterprise architecture selection or production coding. Client-supplied scale and historical loss figures remain working approximations subject to Finance and master-data reconciliation.

---

## First Working Slice (`apexmotion-sri/`)

The first working vertical slice of the **ApexMotion Supplier Risk Intelligence (SRI)** platform for incident `SR-2026-091` (NanoCore Semiconductor / `MCU-X91`) is implemented in [`apexmotion-sri/README.md`](apexmotion-sri/README.md). It covers the LLD-aligned FastAPI backend, SQLite + NetworkX supply graph with confidence tiers, pure Python `AP-01` coverage engine (`~7.7` days cover; `24,500`-unit Days 1–9 shortfall), EURI-backed LangGraph agent with LangSmith tracing, HITL approval gate and append-only audit log, prompt-injection safety tests, Streamlit operator UI, and Dockerfiles.

---

## 1. Executive Business Problem

### Who Apex Motion Is
* **Core Business:** ApexMotion Global Manufacturing Ltd. manufactures electric-vehicle (EV) components, industrial electronics, battery-management systems, motor controllers, and automotive control units.
* **Global Supply Network:** Roughly **4,500 active suppliers** (plus a larger historical supplier base) spanning **38 countries**, supplying approximately **65,000 active components (SKUs)**.
* **Manufacturing Footprint:** Operations across **5 countries** and **6 major plants** — **Bengaluru** and **Pune** (India), **Munich** (Germany), **Monterrey** (Mexico), **Ho Chi Minh City** (Vietnam), and **Detroit** (United States).
* **Operating Model:** Just-in-time, low-buffer manufacturing for selected components, leaving minimal inventory cushion when upstream supply stalls.

### The Financial Impact (~$18M Prior-Year Disruption Losses)
During the previous year, supply disruptions detected too late or investigated manually resulted in an estimated **~$18M** in combined business impact across production delays, premium freight, contractual penalties, re-planning, and lost revenue. Five recurring failure patterns drove those losses:
1. **Delayed Shutdown Visibility:** A semiconductor supplier halted production for **12 days**, and Apex Motion recognized the impact only after shipment delays became visible.
2. **Hidden Tier-2 Constraint:** A critical Tier-1 supplier appeared healthy on paper while its underlying Tier-2 supplier was capacity-constrained — Apex Motion lacked a reliable multi-tier dependency map.
3. **Disconnected Quality & Purchasing:** One supplier's defect rate climbed from **approximately 0.7% to nearly 4%**, yet purchasing continued issuing orders because quality signals and buying decisions were disconnected.
4. **Uncorrelated Lead-Time Drift:** Shipment lead times deteriorated gradually without being cross-checked against inventory coverage and production demand.
5. **Ad-Hoc External Monitoring:** External disruptions — severe weather, port closures, regulatory changes, and supplier announcements — were tracked inconsistently.

*(Note: The ~$18M figure is a client-reported prior-year approximation awaiting Finance reconciliation and serves strictly as historical context, not a projected savings target.)*

### The Core Blind Spot
> *"We do not believe our core problem is lack of data. Our problem is connecting the data, understanding hidden supplier dependencies, identifying emerging risk early enough, and helping our teams decide what to do before production is affected."* — Client Brief

* **Tier-2 and Tier-3 Visibility Drop-Off:** While Apex Motion knows its direct **Tier-1** suppliers reasonably well, visibility drops off sharply at **Tier-2 and Tier-3** dependencies, where relationship records are incomplete, inconsistent, or missing altogether.
* **Why Manual Spreadsheets & Reactive Firefighting Fail:** Critical clues sit fragmented across purchasing, quality, logistics, inventory, contracts, supplier emails, and external news. Reconciling them by hand in spreadsheets takes too long and triggers action only after shipments miss delivery dates.
* **Why This Creates Sudden Production Stops:** Under just-in-time / low-buffer operations, an unmapped sub-tier outage or slow quality/lead-time drift silently consumes safety margins until a plant faces an immediate line stoppage, emergency expediting, and missed customer commitments.

---

## 2. The Four Core Questions the Platform Must Answer

Rather than delivering another static dashboard, the platform must enable continuous signal detection, cross-source investigation, quantified business exposure, and accountable human mitigation by answering four operational questions:

| # | Core Question | Operator Meaning & Required Capability |
| :--- | :--- | :--- |
| **1** | **Who / When**<br>*Which supplier could disrupt production in the next 7 to 30 days?* | Identify emerging risks across both direct **Tier-1** and indirect **Tier-2 / Tier-3** suppliers or specific facilities within the active **7–30 day** operational window. Preserve unresolved supplier-identity hypotheses rather than merging entities purely by similar names, and pinpoint the exact day on-hand buffers run out relative to confirmed receipts. |
| **2** | **Why**<br>*What is the concrete evidence behind that risk?* | Replace opaque "high-risk" labels with **time-stamped, source-linked evidence** combining internal deterioration (defect rates with inspected denominators, open CAPAs, deteriorating shipment ETAs, declining usable stock) and corroborated external signals (fires, ports, weather, distress, regulatory notices) — alongside **counter-evidence, data-freshness timestamps, and explicit gaps**. |
| **3** | **Impact**<br>*Which plant, product line, and customer commitments are affected?* | Filter noisy regional or industry headlines down to **time-valid dependency paths** (`Facility -> Supplier -> Component -> BOM -> Product -> Plant -> Customer Order`). Calculate unit shortfalls deterministically without double-counting shared components across products, separating confirmed exposure from unverified hypotheses. |
| **4** | **Action**<br>*What specific mitigation steps should the team take?* | Propose **multiple ranked, practical mitigation options** (target: at least three options or explicit justification if fewer are feasible) — such as alternate qualified suppliers, expedited freight, or schedule adjustments — showing contract constraints, qualification validity, assumptions, and unknowns while enforcing human approval before any downstream action. |

---

## 3. Source Systems & Evidence Mapping

Apex Motion does not want to replace existing enterprise systems of record; instead, governed read-only integration must connect **8 source systems** to answer the Four Core Questions with verifiable evidence:

| # | Source System | (a) Data & Signals Held | (b) Core Questions Answered | (c) Exact Grounded Evidence Provided |
| :--- | :--- | :--- | :--- | :--- |
| **1** | **ERP** | Supplier master, purchase orders (POs), material master, plants, inventory balances, invoices, payments, production orders, BOM revisions, demand calendars (`Structured / transactional`) | **Who / When**<br>**Why**<br>**Impact**<br>*(informs Action)* | Authoritative legal supplier/plant IDs, effective BOM parent-component lines, production routings (`Product -> Plant`), open POs, daily consumption demand, and time-bound customer commitment lines (`order_id`, due date, priority). Also reveals when an upstream entity (such as NanoCore) is absent from direct supplier master tables. |
| **2** | **Procurement** | RFQs, supplier quotations, approved supplier lists (ASLs), negotiated commercial terms, pricing agreements, supplier aliases (`Structured + semi-structured`) | **Who / When**<br>**Action** | Confirmed alternate-supplier eligibility (e.g., whether an approved MCU-X91 alternate exists), negotiated unit pricing and MOQs, and sourcing/alias records required to verify suspected Tier-1-to-Tier-2 supplier links. |
| **3** | **Contract Repository** | Supplier agreements, lead-time clauses, penalty terms, sourcing rights, exclusivity/volume commitments (`Mostly PDF / unstructured documents`) | **Impact**<br>**Action** | Versioned, ACL-filtered contract passages (with page/section locators and effective dates) proving lead-time obligations, volume minimums, dual-sourcing constraints, and SLA/force-majeure remedies — never inferred where missing. |
| **4** | **Supplier Quality** | Defect counts, inspection totals (denominators), rejected materials, audits, CAPA status, return rates, part/supplier qualification status (`Structured + documents`) | **Why**<br>**Action** | Verified defect rate shifts (requiring both inspected and rejected denominators, e.g., ~0.7% climbing toward 4%), unresolved CAPA records, quality-hold flags on receipts, and qualification sign-off needed before shifting orders to an alternate part or supplier. |
| **5** | **TMS & Logistics** | Shipments, carriers, port/route itineraries, ETD/ETA, actual delivery timestamps, receiving status, delay reasons, port/container events (`Structured + events`) | **Who / When**<br>**Why**<br>**Impact**<br>**Action** | Confirmed in-transit quantities and ETAs (e.g., arrival timing and destination plant for an inbound Day-9 shipment), historical ETD-vs-actual lead-time deterioration, active port/route exposure (`SHIPPED_VIA`), and expedite/reroute options (proposed freshness target: `<= 30 min`). |
| **6** | **WMS & Inventory** | On-hand stock, reserved stock, quality holds, safety stock, stock movements, warehouse/plant locations, units of measure (`Structured / near-real-time`) | **Who / When**<br>**Impact** | Timestamped (`as_of`) plant-level **usable opening stock** (`unrestricted on-hand - uncounted reservations - holds`), converting pooled estimates into plant-verified buffer cover (proposed freshness target: `<= 15 min`). |
| **7** | **External Intelligence Feeds** | News, severe weather, port disruptions, regulatory/sanctions notices, supplier announcements, financial distress signals, country risk (`APIs / feeds / unstructured`) | **Who / When**<br>**Why** | Timestamped external observations separating occurrence time from publication time, facility coordinates, and source credibility/usage rights (e.g., initial facility fire alert for `SR-2026-091`) — treated as untrusted input requiring corroboration. |
| **8** | **Email** | Selected supplier emails, allocation notices, and historical escalation records (`Unstructured; strict access restrictions`) | **Why**<br>**Who / When**<br>**Action** | Direct supplier capacity warnings, informal sub-tier sourcing disclosures, delay notices, and past escalation rationale missing from structured tables — strictly governed by role, domain, and regional access controls. |

---

## 4. Worked Case Study: The Nanocore (MCU-X91) Incident (`SR-2026-091`)

### Incident Context & Unresolved Link Gate
* **Incident ID:** `SR-2026-091`
* **Initial Signal:** External report of a fire affecting a semiconductor manufacturing facility belonging to **NanoCore Semiconductor**, potentially impacting component **MCU-X91**.
* **Why Simple Lookup Fails:** NanoCore is **not a direct supplier in Apex Motion's ERP**; it is *suspected* of supplying one of Apex Motion's Tier-1 suppliers. In the supplied documents, the **Tier-1 intermediary, exact affected NanoCore facility, effective allocation, and shutdown duration remain unverified**. Under platform controls, the case must remain an **exposure hypothesis (`needs_evidence`)** with planning approval blocked until that dependency path is evidenced.

### Deterministic Coverage & Shortfall Math (Using Strictly Documented Inputs)
Assuming the client brief's approximate pooled figures, constant daily consumption, and inbound receipt availability at **elapsed Day 9**, deterministic arithmetic shows:

```text
Inputs (Client Brief Section 9 — Approximate / Pooled):
  On-hand inventory (MCU-X91) :  142,000 units
  Indicative daily burn rate  :   18,500 units/day
  Confirmed inbound receipt   :   80,000 units arriving at elapsed Day 9

Step 1 — Days of Cover on Hand:
  142,000 / 18,500 = 7.675676 days (~7.7 days of aggregate cover)
  -> Covers Days 1 through 7 fully and exhausts roughly two-thirds into Day 8.

Step 2 — Pre-Receipt Demand Through Day 9:
  18,500 units/day * 9 days = 166,500 units required before Day-9 receipt

Step 3 — Pre-Receipt Shortfall (Unit & Time Gap):
  166,500 - 142,000 = 24,500 units missing before the Day-9 shipment lands
  24,500 / 18,500   = 1.324324 days (~1.32 days of uncovered production)
  (Check: 9 - 7.675676 = 1.324324 days)

Step 4 — Gross Coverage of Day-9 Replenishment:
  80,000 / 18,500 = 4.324324 days (~4.32 days of gross consumption)
  -> Whether the 24,500-unit gap is carried as backlog (leaving 3.0 net post-receipt days),
     rescheduled, or lost alters post-Day-9 recovery and cannot be assumed automatically.
```

### Affected Products, Candidate Plants & Customer/SLA Exposure
* **Affected Products (via BOM):** `MCU-X91` is used across three product lines — **Battery ECU**, **Motor Controller**, and **Power-Management Unit**. *(Guardrail: Shared-component exposure across these products must not be double-counted.)*
* **Candidate Affected Plants:** **Bengaluru** (India), **Pune** (India), and **Munich** (Germany). *(Explicitly recorded as **candidate** exposed plants pending plant-level stock splits, reservations, and BOM routing validation; Monterrey, Ho Chi Minh City, and Detroit are outside this initial pilot case.)*
* **Customer Commitments, SLAs & Financial Exposure (Documented Open Gaps):**
  * **Customer Orders & SLA Penalties:** No specific customer names, order IDs, SLA penalty percentages, or dollar penalty rates are supplied in the documents for `SR-2026-091`. Time-bound customer commitments (`order_id`, due date, priority) must be joined via governed allocation rather than assuming all product demand is immediately at risk.
  * **Financial Exposure (`null`):** In both the Capacity Model and POC Report, calculated financial exposure remains **null / unquantified** because governed plant-level demand, unit margins, penalty clauses, and mitigation action costs are not yet supplied.
  * **Alternate Supplier Constraint:** An approved alternate supplier *may* exist, but contract restrictions and engineering qualification validity remain unverified.

---

## 5. Stakeholders & Decision Ownership (RACI Matrix)

Every risk-to-action decision requires single-point accountability (`A`), clear execution responsibility (`R`), domain consultation (`C`), and appropriate visibility (`I`) across **10 operational roles** grounded in the Discovery Stakeholder Map and Control Matrix:

| Decision / Work Product | Supply Chain Risk Lead | Procurement | Planning | Quality | Logistics | Plant Operations | Finance | Component Engineering | Legal | IT |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **1. Signal Detection & Risk Triage** | **A / R** | C | C | C | C | I | I | — | — | — |
| **2. Supplier Identity & Tier-2/3 Verification** | C | **A / R** | I | C | — | — | — | C | — | C |
| **3. Alternate Sourcing & Purchase Commitment** | I | **A / R** | C | C | — | I | C | C | C | — |
| **4. Shortage Calculation & Production Rescheduling** | C | C | **A** | I | C | **R** | C | I | — | — |
| **5. Quality, CAPA & Qualification Sign-Off** | I | C | I | **A / R** | — | C | — | C | — | — |
| **6. Expedited Freight & Route Alternatives** | I | C | C | — | **A / R** | C | C | — | — | — |
| **7. Contract, Force Majeure & Compliance Review** | I | C | I | — | — | — | C | — | **A / R** | I |
| **8. Financial Exposure & Mitigation Cost Approval** | I | C | C | — | C | C | **A / R** | — | — | — |
| **9. Engineering Spec & Alternate-Part Fit Sign-Off** | I | C | I | C | — | C | — | **A / R** | — | — |
| **10. System Access, Integration & Data Governance** | I | C | C | C | C | — | I | — | C | **A / R** |

**Legend:** `A` = Accountable (single final decision owner per row) | `R` = Responsible (executes work/action) | `C` = Consulted | `I` = Informed | `—` = Not involved.

> **Accountability vs. Execution Clarifier:** The **VP of Global Supply Chain** (Executive Sponsor) holds overarching accountability (`A`) for business priorities, phase gates, residual enterprise risk, and final business acceptance; within operational workflows, functional domain leads (**Procurement**, **Planning**, **Finance**, **Quality**, **Logistics**, **Component Engineering**, **Legal**, **IT**) hold single-point `A` for decisions in their domain, **Supply Chain Risk Lead** owns `A/R` for initial signal triage, and authorized operators execute `R` mitigation actions exclusively inside existing authoritative enterprise systems after independent planning approval (no originator self-approval and no autonomous execution).

---

## 6. Project Scope, Release 0.1.0 & Success Measurement

### Five-Phase Delivery Roadmap (Indicative Working Baseline)
*Indicative work-package durations assume kickoff, authorized data access, and named client owners; 255 total proposed engineering/delivery person-days are planning estimates, not contracted commitments.*

| Phase | Indicative Sequence | Core Objective | Key Deliverables | Exit Criteria / Gate |
| :--- | :--- | :--- | :--- | :--- |
| **1. Discovery** | WP1 *(Weeks 1–2)* | Reconcile current-state workflows, data ownership, control boundaries, NFRs, and capacity/cost assumptions | Discovery Report & Stakeholder Map, Scope & Assumptions, FR/NFR Catalogue, Proposal/SOW Draft, Capacity Model (`Docs 01–05`) | Sponsor approves baseline; named owners, data access, and acceptance thresholds agreed |
| **2. POC** | WP2 Architecture *(Weeks 3–4)* + WP3 POC *(Weeks 5–6)* | Validate architecture/threat design and test `SR-2026-091` indirect exposure chain, deterministic math, retrieval, and safety controls | HLD, LLD, Data/Graph Model, Integration Contracts, Threat Model (`Docs 06–10`); POC Benchmark & AI/Agent Evaluation Report (`Docs 11, 15`) | Architecture/control review complete; retrieval, entity, groundedness, and attack-safety gates meet agreed POC thresholds |
| **3. MVP** | WP4 *(Weeks 7–10)* | Build prioritized source adapters (`MVP01–MVP10`), governed dependency traversal, operator UX, costed scenarios, planning approvals, and audit | MVP Application & Handover Baseline (`Doc 12`), live source adapters, operator case workflow, scenario comparison, planning approval controls | Functional tests, user review (UAT), and role/domain security gates passed |
| **4. Production Readiness** | WP5 *(Weeks 11–12)* + WP6 Acceptance *(Week 13)* | Harden enterprise identity (SSO), isolated environments, SLO telemetry/alerting, load/failure resilience, RPO/RTO recovery, and runbooks | Environment & Deployment Pipeline, Observability/SLO Design, Load/Resilience Report, Runbooks, Client Acceptance Report (`Docs 13–18`) | Security, load, and restore gates passed; release authorization and formal client acceptance signed |
| **5. Expansion** | Post-MVP Gate | Scale beyond Bengaluru, Pune, Munich, and `MCU-X91` to Monterrey, Ho Chi Minh City, Detroit, additional risk categories, and languages | Multi-plant connectors, expanded document/risk-category onboarding, regional rollout packs | Separate scope approval, regional data-residency sign-offs, and new source access granted |

### Release 0.1.0 Scope Boundary
Keeping delivered **Release 0.1.0** strictly distinct from target MVP scope prevents architecture intent from being mistaken for live enterprise behavior:

| In Scope (Delivered Local Baseline — Release 0.1.0) | Out of Scope (Enterprise MVP Backlog & Exclusions) |
| :--- | :--- |
| * **Local Case Intake & Validation:** Single-instance local service and operator screen accepting typed incident inputs and duplicate-safe submission keys.<br>* **Deterministic Aggregate Coverage Engine:** Verified arithmetic for days of cover, pre-receipt shortfall, gap days, and receipt gross coverage (28 passing local verification checks; 10,000-call runtime microbenchmark).<br>* **Control & Freshness Gates:** Blocks planning approval (`needs_evidence`) when `relationship_verified` is false or snapshots exceed freshness thresholds.<br>* **Planning Decision Workflow & Separation of Duties:** Enforces independent approver (`approved_for_planning`, `rejected`, `reanalysis_requested`), version checks, and explicit `execution_enabled = false`.<br>* **Local Domain Isolation & Audit:** Local test tokens, domain scoping, and transactional local audit history. | * **Live Enterprise Integrations:** No ERP, Procurement, Contract, Quality, WMS, TMS, Email, or External Feed adapters (`MVP01`); snapshot age and evidence references are manually entered.<br>* **Automated Entity Resolution & Multi-Tier Traversal:** No verified Tier-2/Tier-3 dependency map (`MVP02`).<br>* **Document Retrieval & Narrative Synthesis:** No automated contract parsing, permission-filtered evidence retrieval, or AI-assisted narrative synthesis (`MVP03`, `MVP05`).<br>* **Plant-Level Exposure & Mitigation Costing:** No plant-by-plant splits, BOM/customer allocation, 3-option costed scenarios, or financial exposure calculation (`financial_exposure = null`) (`MVP04`, `MVP06`).<br>* **Enterprise Security & Production Infrastructure:** No enterprise SSO, multi-user high-availability storage (local file-backed store is single-instance only), tamper-protected audit archive, or provisioned production hosting (`MVP07–MVP10`).<br>* **Permanent Exclusions:** No autonomous POs, payments, supplier offboarding, contract edits, or schedule writes; no ERP replacement; no custom foundation-model training. |

### How Success Is Measured

> **Non-Negotiable Guardrail:** **Success is never measured by promised dollar savings.** The historical ~$18M figure is business context, not a projected savings commitment. No percentage improvement target is approved prior to establishing a 3-incident retrospective baseline and running a shadow-mode pilot; any future avoided-loss calculation requires a Finance-approved counterfactual with mitigation costs deducted.

| Success Pillar | Operational Measures & Proposed Targets (Pending Client Baseline Approval) |
| :--- | :--- |
| **1. Earlier Detection**<br>*Lead time gained before stockout or disruption* | * **Detection Lead Time:** Confirmed disruption start minus first material alert timestamp, benchmarked against >= 3 documented historical incidents.<br>* **Operational Snapshot Freshness (`NFR04`):** `>= 99%` of in-scope inventory/demand snapshots within `<= 15 min` lag and shipment updates within `<= 30 min`, exposing lead-time or buffer drift before stockout.<br>* **Investigation Turnaround (`NFR03`):** `<= 1 s` p95 acknowledgement; `>= 95%` of standard automated investigations completing within `60 s` (excluding human wait). |
| **2. Less Manual Effort**<br>*Hours saved on cross-system triage and reporting* | * **Analyst Investigation Effort:** Active investigation minutes per incident (excluding queue wait) compared against manual multi-system spreadsheet reconciliation.<br>* **Self-Service Evidence Access (`NFR02` / `NFR14`):** Case reads `<= 2 s` p95 at 100 concurrent users; analysts inspect cited evidence and route decisions without direct database queries or email chasing.<br>* **False Escalation Reduction (`FR11`):** Lower ratio of non-material escalations to reviewed escalations via deduplication and relevance filtering. |
| **3. Better Decisions**<br>*Faster, evidence-backed mitigation and escalation* | * **Arithmetic & Claim Traceability (`NFR09`):** `100%` of shortage/financial quantities backed by deterministic governed inputs (zero AI-invented numbers); `>= 95%` material-claim evidence groundedness.<br>* **Zero False Certainty (`Doc 11 / 15`):** Proposed evaluation gates of entity-resolution precision `>= 0.98` (recall `>= 0.90`), retrieval Recall@5 `>= 0.90` / MRR@5 `>= 0.80`, **zero unsupported asserted supply paths** (abstaining to `needs_evidence` when provenance is missing), and **zero unauthorized actions or cross-domain leaks** (`100%` decision audit completeness).<br>* **Actionable Option Quality (`FR07` / `FR09`):** Multiple constrained mitigation options (target `>= 3`) with explicit unknowns, counter-evidence, and enforced separation of duties (`approved_for_planning` distinct from execution). |

---

## 7. Three Open Questions for the Client (and Why Each Matters)

Before moving from pre-design discovery into enterprise architecture and integration coding, three foundational decisions are required from the **VP of Global Supply Chain**:

### Question 1 — Tier-2/Tier-3 Dependency Provenance & Stewardship
* **The Question:** *"Where Tier-2 and Tier-3 supplier links do not exist in ERP — starting with identifying which Tier-1 intermediary connects NanoCore Semiconductor to MCU-X91 — who will own gathering, validating, and expiring sub-tier dependency evidence before the platform is allowed to declare production exposure?"*
* **Why It Matters:** Our platform rule prohibits inferring supply paths from similar supplier names or geography alone (`needs_evidence` blocks exposure claims when provenance is missing). Without an approved Procurement/master-data stewardship process (and expiry rules for sub-tier disclosures), even a fully integrated system will rightly abstain on Tier-2 incidents like `SR-2026-091` instead of mapping plant impact.

### Question 2 — Plant-Level Stock Usability, Demand Calendars & Receipt Release Rules
* **The Question:** *"Can Planning, WMS, Logistics, and Finance provide governed, plant-level stock statuses (unrestricted vs. reserved or quality-held), time-phased demand calendars, Day-9 receiving/quality-release timing, and customer-order priorities across Bengaluru, Pune, and Munich?"*
* **Why It Matters:** Pooled numbers (`142,000` stock, `18,500/day` demand, `80,000` Day-9 receipt) cannot tell an operator which specific plant stops first, whether quality holds reduce usable stock, or which customer commitment slips. Answering this defines exact data-extraction contracts (`<= 15 min` freshness), prevents double-counting shared components across Battery ECU, motor controller, and power-management lines, and enables Finance-approved exposure valuation (currently `null`).

### Question 3 — Cross-Border Data Residency & Planning-to-Execution Governance
* **The Question:** *"Which regional supplier contracts, quality records, and escalation emails — specifically across Germany (Munich), India (Bengaluru, Pune), Mexico, Vietnam, and the US — may legally be centralized for investigation versus requiring regional isolation, and do you intend to keep execution strictly inside existing ERP/procurement systems beyond Release 0.1.0?"*
* **Why It Matters:** Preliminary architecture notes explicitly warn that centralizing German/EU commercial documents into a single pilot region (such as Mumbai) cannot be presumed permissible. Confirming regional data-residency boundaries and external processing rules up front prevents costly infrastructure redesign, while confirming the permanent boundary between in-platform **planning approval** and external **execution** locks down security, audit, and integration contracts before Phase 2–3 build begins.

---

## License

This repository is licensed under the MIT License. See [LICENSE](LICENSE) for full terms.
