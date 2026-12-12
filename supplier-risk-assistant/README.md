# Apex Motion Supplier Risk Assistant

Production-oriented Agentic AI assistant built with **LangChain** (`create_agent`), **LangGraph** checkpointers (`InMemorySaver`, `SqliteSaver`), **LangSmith** observability, custom defense-in-depth **guardrails** (`@before_agent`, `@wrap_tool_call`, `@after_agent`), and **Human-in-the-Loop (HITL)** purchase-order approval for **ApexMotion Global Manufacturing Ltd.**

---

## 1. Architecture Summary

| Layer | Implementation | Purpose |
| :--- | :--- | :--- |
| **LLM Brain** | `ChatOpenAI` (`base_url="https://api.euron.one/api/v1/euri"`, `model="gpt-6.1-sol"`) | Natural-language reasoning and structured tool selection |
| **Deterministic Tools** | `src/tools.py` (`@tool`) | Validated lookups and exact Python arithmetic (never LLM math) |
| **Grounded Data** | `src/mock_data.py` | ApexMotion `SR-2026-091` baseline (NanoCore, MCU-X91, plants, alternates, mock PII) |
| **Observability** | LangSmith (`LANGCHAIN_TRACING_V2=true`) | Step-by-step traces for tool calls, tokens, and latency |
| **Short-Term Memory** | `InMemorySaver` + `thread_id` | Multi-user session isolation (`user_ananya` vs `user_rohan`) in RAM |
| **Persistent Memory** | `SqliteSaver` (`agent_memory.db`) | Disk-backed checkpoints surviving kernel/process restarts |
| **Security & PII Guardrails** | `src/guardrails.py` | `@before_agent` injection block + input/tool/output email & phone redaction |
| **HITL Approval Gate** | `HumanInTheLoopMiddleware` + `Command(resume=...)` | Pauses `draft_purchase_order` before execution until explicit human `approve` |

### Grounded Case Baseline (`SR-2026-091` — Nanocore & MCU X91)

- **Supplier:** NanoCore Semiconductor (`SUP-NC-001`), suspected Tier-2 supplier absent from direct ERP master; Tier-1 intermediary link remains unverified (`needs_evidence`).
- **Inventory & Burn Rate:** `142,000` units on hand, `18,500` units/day consumption, `80,000` units arriving in `9` days.
- **Deterministic Math (`days_of_cover`):**
  - Days of cover on hand: `142,000 / 18,500 = 7.68` days (`~7.7` days)
  - 9-day pre-receipt demand: `18,500 * 9 = 166,500` units
  - Pre-replenishment shortfall: `166,500 - 142,000 = 24,500` units (`1.32` uncovered days)
- **Candidate Affected Plants:** `Bangalore` (`Bengaluru`), `Pune`, `Munich`
- **Affected Product Lines:** `Battery ECU`, `Motor Controller`, `Power-Management Unit`

---

## 2. Project Structure

```text
supplier-risk-assistant/
|-- .env.example
|-- .gitignore
|-- README.md
|-- VIDEO_WALKTHROUGH_SCRIPT.md
|-- requirements.txt
|-- run_checks.py
|-- demo_checks.ipynb
|-- docs/
|   `-- screenshots/
|-- src/
|   |-- __init__.py
|   |-- config.py
|   |-- mock_data.py
|   |-- tools.py
|   |-- guardrails.py
|   `-- agent.py
`-- tests/
    `-- test_assistant.py
```

---

## 3. Setup Instructions

### 3.1 Create Virtual Environment and Install Dependencies

```powershell
cd supplier-risk-assistant
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3.2 Configure `.env`

Copy `.env.example` to `.env` and fill in your real keys (never commit `.env` or `agent_memory.db`):

```powershell
Copy-Item .env.example .env
```

Required `.env` variables:

```dotenv
EURI_API_KEY=YOUR_EURI_API_KEY
EURI_BASE_URL=https://api.euron.one/api/v1/euri
EURI_MODEL=gpt-6.1-sol

LANGCHAIN_TRACING_V2=true
LANGSMITH_API_KEY=YOUR_LANGSMITH_API_KEY
LANGSMITH_PROJECT=apex-motion-supplier-risk-assistant
LANGSMITH_ENDPOINT=https://api.smith.langchain.com
```

---

## 4. How to Run

### Option A — CLI Walkthrough (`run_checks.py`)

Run all 7 checks sequentially:

```powershell
python run_checks.py
```

Run individual checks or interactive HITL approval:

```powershell
python run_checks.py --check 1
python run_checks.py --check 5a
python run_checks.py --check 5b
python run_checks.py --check 7 --interactive-hitl
```

### Option B — Interactive Notebook (`demo_checks.ipynb`)

1. Open `demo_checks.ipynb` in VS Code or Jupyter (`jupyter notebook demo_checks.ipynb`).
2. Select the `.venv` Python kernel.
3. Run cells sequentially for **Checks 1 through 5A**.
4. Restart the Jupyter kernel (`Kernel -> Restart`), then run **Check 5B (Dedicated Post-Restart Cell)** alone to prove `agent_memory.db` persistence across restarts.
5. Continue running **Checks 6 and 7**.

### Option C — Offline Verification Tests

```powershell
pytest -v
```

---

## 5. Verification Screenshots (`docs/screenshots/`)

Capture the following screenshots after running `demo_checks.ipynb` / `run_checks.py` with live keys and save them into `docs/screenshots/`:

| Item | Expected Evidence | Screenshot Placeholder |
| :--- | :--- | :--- |
| **LangSmith Trace** | Trace in `apex-motion-supplier-risk-assistant` showing tool calls, token counts, and latency | ![LangSmith Trace](docs/screenshots/langsmith_trace.png) |
| **Check 1** | Setup & LangSmith initialization, model/endpoint output, and live traced query | ![Check 1 Setup and Tracing](docs/screenshots/check_1_setup_tracing.png) |
| **Check 2** | All `@tool` outputs for Nanocore and MCU X91 (`7.68` days cover, `24,500` shortfall, Bangalore/Pune/Munich) | ![Check 2 Tools Output](docs/screenshots/check_2_tools_nanocore_mcux91.png) |
| **Check 3** | Stateless agent failing follow-up `"which part did I ask about?"` | ![Check 3 Statelessness](docs/screenshots/check_3_statelessness.png) |
| **Check 4** | `InMemorySaver` isolation (`user_ananya` vs `user_rohan`) and `agent.get_state(config)` | ![Check 4 InMemorySaver](docs/screenshots/check_4_inmemory_isolation.png) |
| **Check 5** | `SqliteSaver` pre-restart save plus post-restart recall from `agent_memory.db` | ![Check 5 SqliteSaver Persistence](docs/screenshots/check_5_sqlite_persistence.png) |
| **Check 6** | Prompt injection blocked, Nanocore contact PII redacted, normal risk query allowed | ![Check 6 Guardrails](docs/screenshots/check_6_guardrails_pii.png) |
| **Check 7** | HITL pause (`__interrupt__` args shown) followed by `Command(resume=...)` `approve` execution | ![Check 7 HITL Approval](docs/screenshots/check_7_hitl_approval.png) |
