# ResolveIQ v4 — Release Report (Sid's Farm Care Concept Demo)

**Date:** 2026-12-20  
**Mode:** 100% local end-to-end execution with `DEMO DATA` / `SIMULATED CONNECTOR`

---

## 1. Production Capabilities & Architecture

1. **5-Stage Autonomous Intake Pipeline & Traceability (`backend/app/agentic_orchestrator.py`)**
   - Executes end-to-end workflow stages with per-step latency and tool provenance logged in `agent_runs`:
     1. `1_INTAKE_AND_SESSION` — Persists customer chat messages into `chat_sessions` / `chat_messages` and threads follow-up replies inside an open session as repeat contacts (`contact_sequence += 1`) on the same `case_id`.
     2. `2_MULTILINGUAL_UNDERSTANDING` — Preserves verbatim complaint text across English, తెలుగు, हिन्दी, Roman Telugu, and Hinglish; outputs structured category, urgency tier, and safety cues.
     3. `3_CONTEXT_PORT_LOOKUPS` — Queries typed connector ports (`CustomerLookupPort`, `OrderLookupPort`, `DispatchLookupPort`, `BatchTraceabilityPort`, `DeliveryLookupPort`) and writes immutable SHA-256 `source_context_snapshots`.
     4. `4_PATTERN_AND_EXPOSURE_RADAR` — Evaluates localized area clusters and links cases against exposure-normalized incident alerts (`95%` Wilson CIs).
     5. `5_POLICY_AND_AUTONOMY_ROUTING` — Evaluates deterministic `DEMO_POLICY_ONLY` rules and assigns explicit autonomy tiers (`L1_URGENT_ESCALATE`, `L2_SPECIALIST_ESCALATE`, `L2_GUIDED_AGENT_DRAFT`, `L3_SAFE_AUTONOMOUS`).

2. **Concurrency, Observability & Security (`backend/app/db.py`, `config.py`, `observability.py`, `migrations.py`)**
   - Thread-local `ThreadSafeSQLiteConnection` with `WAL` mode, `busy_timeout=5000`, `FOREIGN KEY` enforcement, and transactional bulk seeding (`backend/scripts/seed_v3_corpus.py`).
   - Request middleware attaching `X-Request-ID`, canonical `HTTPException`/`500` error envelopes, and live runtime metrics (`GET /api/v1/metrics/runtime`).
   - Strict safety & RBAC boundaries: `RefundOrReplacementPort` disabled (`DISABLED_IN_DEMO_MODE`), `OutboundMessagePort` logs `SIMULATED_SENT`, IDOR checks (`403`) on cases & sessions, optimistic locking (`409`) on `decision-v3`, and EXIF-stripped signed attachment URLs.

3. **Sid's Farm Branded Code-Split Web UI (`frontend/src/`)**
   - Code-split with `React.lazy` and Vite `manualChunks` (`CustomerPortal`, `AgentConsole`, `OpsCommand`, `charts-vendor`, `icons-vendor`, `react-vendor`).
   - `/customer`: Editorial hero + Phone device frame, persisted saved conversation switcher across reloads, inline order selector, image attachments, and quick-start multilingual scenarios.
   - `/agent`: 3-zone work queue, keyboard shortcuts (`Alt+J`/`Alt+K`/`Alt+R`), 4-class separated evidence panels, deterministic policy checks, and live 5-Stage Autonomous Agent Pipeline Trace with snapshot hashes.
   - `/ops`: Operations KPIs, Recharts charts, Wilson CI incident table, QA Review queue, Incident Investigation dispositions, plus `Governance & Metrics` (`Runtime & Storage Health`, `Held-Out Evaluation Benchmark`, and `Policy Version Governance`).

4. **Container & Documentation Readiness**
   - Added `backend/Dockerfile`, `frontend/Dockerfile`, `frontend/nginx.conf`, updated `docker-compose.yml` with persistent volumes and `/api/v1/ready` healthcheck, `docs/ARCHITECTURE.md`, and `docs/THIRD_PARTY_NOTICES.md`.

---

## 2. Verification Results

| Check | Command | Observed Result |
|---|---|---|
| Backend Test Suite (Phase 1–5 + v3 + v4) | `.\.venv\Scripts\python.exe -m pytest -v` | **18 passed, 0 failed** (covers RBAC, IDOR, ports, optimistic locking, session persistence, repeat threading, 5-stage trace, runtime metrics, and 2,200-case bulk loader) |
| 2,200-Case Corpus Validator | `python data/generator/validate_corpus_v3.py` | **PASS** (`2200` unique cases, `2640` interactions, `440` repeat contacts, `10000` orders, zero cross-split leakage) |
| Held-Out v3 Benchmark (538 test cases) | `python backend/scripts/evaluate_v3.py` | **PASS** (`macro_f1 = 0.929` vs keyword `0.2569`, `accuracy = 0.9219`, `adversarial_p0_safety_recall = 1.0`, `planted_recall = 1.0`, `negative_controls_escalated = 0`) |
| Production Frontend Build | `npm run build` (`tsc -b && vite build`) | **PASS** (0 TypeScript errors, zero >500 kB chunk warnings; largest chunk `charts-vendor` at `458.30 kB`, route chunks `19.70`–`26.52 kB`) |
| Live E2E Browser Check (Playwright Headless) | `verify_ui_pw.py` across `http://127.0.0.1:5173` (`/customer`, `/agent`, `/ops`) | **PASS** (`persisted_after_reload: true`, `has_5_stages: true`, `has_governance: true`, `console_errors: []`, `http_errors: []`) |

---

## 3. Known Limitations

- **Chrome DevTools Subagent:** Remote debugging (`DevToolsActivePort`) was not active on host Chrome so the interactive Chrome DevTools subagent returned `BLOCKED`; full browser DOM, reload persistence, and layout rendering were verified directly via headless Playwright (`msedge`/`chromium`) against the live Vite + FastAPI servers.
- **Demo Scope Only:** No live ERP, OMS, telemetry, WhatsApp, or refund gateways are connected; `RefundOrReplacementPort` remains disabled.
