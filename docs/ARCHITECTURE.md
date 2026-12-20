# ResolveIQ Architecture — Sid's Farm Care Concept Demo

> **Scope & Safety Boundary:** All data, policies (`DEMO_POLICY_ONLY`), and connector integrations (`SyntheticDemoAdapter`) run 100% locally in synthetic demo mode. Autonomous refunds are strictly disabled, and AI cannot issue food-safety certifications or author QA conclusions.

## 1. End-to-End Request & Agentic Flow

```mermaid
flowchart LR
    C["/customer<br/>Care Portal"] -->|POST /api/v1/customer/chat<br/>+ session_id + image| OBS["Observability Middleware<br/>X-Request-ID & Error Envelope"]
    OBS --> ORQ["5-Stage Autonomous Agent<br/>agentic_orchestrator.py"]
    subgraph Agent Stages
        S1["1_INTAKE_AND_SESSION<br/>Preserve verbatim script & session"] --> S2["2_MULTILINGUAL_UNDERSTANDING<br/>PII-minimized classification"]
        S2 --> S3["3_CONTEXT_PORT_LOOKUPS<br/>Order/Dispatch/Batch/Delivery Ports + SHA-256 Snapshot"]
        S3 --> S4["4_PATTERN_AND_EXPOSURE_RADAR<br/>Area cluster + exposure incident sync"]
        S4 --> S5["5_POLICY_AND_AUTONOMY_ROUTING<br/>L1_URGENT_ESCALATE / L2_SPECIALIST_ESCALATE / L2_GUIDED_AGENT_DRAFT / L3_SAFE_AUTONOMOUS"]
    end
    ORQ --> S1
    S5 --> DB["SQLite WAL-Mode Store<br/>sessions, cases, interactions, agent_runs,<br/>source_context_snapshots, qa_conclusions"]
    DB --> A["/agent<br/>3-Zone CRM + Trace"]
    DB --> O["/ops<br/>Control Tower & Governance"]
```

## 2. Backend Layers (`backend/app/`)

- **Configuration & Observability (`config.py`, `observability.py`):** Typed `Settings` loader (`DEMO_MODE`, `RESOLVEIQ_DB_PATH`, `LOG_LEVEL`, `ALLOWED_ORIGINS`), thread-safe `RuntimeMetrics` tracking request throughput, `4xx`/`5xx` counts, and p95 latencies, plus `X-Request-ID` tracing and canonical JSON error responses.
- **Concurrency-Safe Persistence (`db.py`, `migrations.py`):** `ThreadSafeSQLiteConnection` maintains thread-local SQLite handles with `WAL` journal mode, `busy_timeout=5000`, `FOREIGN KEY` enforcement, and `isolation_level=None` autocommit so FastAPI `anyio` worker threads execute concurrent dashboard requests safely.
- **Persisted Session & Case Threading (`chat_sessions`, `chat_messages`):** Multi-turn customer conversations persist in SQLite across page reloads (`SESS-...`). Follow-up messages inside an open session automatically attach as `contact_sequence += 1` repeat contacts on the active `case_id` unless starting a new thread.
- **High-Autonomy L3 Autopilot & Staff-Only Interpretation (`autopilot_engine.py`, `pattern_engine.py`, `agentic_orchestrator.py`):**
  - **`L3 · Supervised High Autonomy` (`run_autonomous_autopilot_sweep`):** Evaluates open/pending queue items in a single SQLite write transaction (`~1.1s` for `360` cases) using verified context, pattern checks, and `SIDS_FARM_POLICY_KB` (`POL-WALLET-01`, `POL-DELAY-01`, `POL-VARIATION-01`, `POL-PARTNER-01`), resolving verified routine claims end-to-end (`RESOLVED` + `SIMULATED_SENT`), issuing instant simulated wallet credits (missed/short drops, photo-verified pouch claims, verified delay gestures), drafting containment CAPAs (`ai-autopilot-l3`) on HIGH-severity cluster alerts, and routing food-safety/cluster/tamper exceptions strictly to humans.
  - **`L1_URGENT_ESCALATE`:** Food-safety cue (`foreign object`, `spoilage`, `tampering`, `low confidence safety`) — forces `ESCALATED` status, opens `QA_INVESTIGATION`, and locks `APPROVE` behind `Role.QA_REVIEWER`.
  - **`L2_SPECIALIST_ESCALATE`:** Pattern engine flags `OPS_MANAGER` or `QA_REVIEWER` intervention (route/batch cluster escalation).
  - **`L2_GUIDED_AGENT_DRAFT`:** Missing photo proof, unverified order reference, tamper-risk anomaly, or financial/billing double-charge disputes remain strictly gated in human review (`PENDING_APPROVAL`).
  - **Strict Privacy & Layman Split:** Customer views never expose peer complaint counts, repeat-claim risk labels, or internal codes; Staff views display plain-English **`History & Pattern Conclusion (Staff Only)`** plus **`Supervisor Override / Reopen`** (`POST /api/v1/cases/{case_id}/override`).
- **9 Typed Ports (`ports.py`, `adapters/synthetic_demo.py`):** Decouples business logic from ERP/CRM connectors. `RefundOrReplacementPort` always returns `DISABLED_IN_DEMO_MODE`, and `OutboundMessagePort` logs `SIMULATED_SENT`.

## 3. Frontend Architecture (`frontend/src/`)

- **Brand System:** Reverse-engineered from `https://sidsfarm.com/` (pure `#FFFFFF` canvas, `#070608` charcoal accent, `#FBD880` butter yellow, `#DFF7FF` pastel sky-blue hero/facts, `#D8EDE2` mint QA panels, `#F5EEE7` warm sand claim surfaces).
- **Code-Split Workspaces (`vite.config.ts`, `App.tsx`):** `React.lazy` splits `/customer` (`CustomerPortal.tsx`), `/agent` (`AgentConsole.tsx`), and `/ops` (`OpsCommand.tsx`), with dedicated vendor chunks (`charts-vendor`, `icons-vendor`, `react-vendor`).
- **4-Class Separated Evidence & Agent Trace:** Prevents hallucination by visually separating Unverified Customer Claims, Visual Observations, Verified Source-System Facts, Human QA Conclusions, and live 5-stage `agent_runs` tool traces.

## 4. Deployment

Run with `docker compose up --build` (backend on `:8000` with healthcheck `/api/v1/ready`, Nginx SPA + `/api` reverse proxy on `:5173`, persistent Docker volumes for SQLite and private attachments).
