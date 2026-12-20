# ResolveIQ v4 — Release Report (Sid's Farm Care Concept Demo)

**Date:** 2026-12-20  
**Mode:** 100% local end-to-end execution with `DEMO DATA` / `SIMULATED CONNECTOR`

---

## 1. Production Capabilities & Architecture

1. **Level 3 Supervised High Autonomy & Batch Autopilot (`backend/app/autopilot_engine.py`, `agentic_orchestrator.py`, `policy_kb.py`, `pattern_engine.py`)**
   - Supports synchronous `POST /api/v1/customer/chat`, live NDJSON streaming `POST /api/v1/customer/chat/stream`, queue batch sweeps `POST /api/v1/agent/autopilot/sweep`, live operational autonomy telemetry `GET /api/v1/agent/autonomy-stats`, and audited supervisor override `POST /api/v1/cases/{case_id}/override`.
   - Automates routine verified cases (`61.0%` AI-handled on seeded evaluation: `148` resolved end-to-end, `79` auto-escalated to Ops/QA, `134` held for human review, `63` simulated wallet credits totaling `₹4,651.37`, and `3` auto-drafted HIGH-severity cluster CAPAs in `1,126.0 ms` across `360` open cases) while strictly keeping food safety, missing pouch evidence, isolated repeat tamper flags, and billing disputes under human sign-off.
   - Enforces a clear customer-vs-staff UX split: customers see warm layman progress & responses with zero peer counts or internal policy codes, while support staff see the prominent **`History & Pattern Conclusion (Staff Only)`** card, **`Supervisor Queue`** (`Active`, `Review`, `AI Done`, `All`), and **`Supervisor Override / Reopen`**.

2. **Concurrency, Observability & Security (`backend/app/db.py`, `config.py`, `observability.py`, `migrations.py`)**
   - Thread-local `ThreadSafeSQLiteConnection` with `WAL` mode, `busy_timeout=5000`, `FOREIGN KEY` enforcement, and transactional bulk seeding (`backend/scripts/seed_v3_corpus.py`).
   - Request middleware attaching `X-Request-ID`, canonical `HTTPException`/`500` error envelopes, and live runtime metrics (`GET /api/v1/metrics/runtime`).

3. **Sid's Farm Code-Split Web UI (`frontend/src/`)**
   - Code-split with `React.lazy` and Vite `manualChunks` (`CustomerPortal`, `AgentConsole`, `OpsCommand`, `charts-vendor`, `icons-vendor`, `react-vendor`).
   - `/customer`: Live progressive Agent Thinking card while streaming checks, 1-click **"Simulated Refund (Clean Account)"** scenario (`ORD-DEMO-CLEAN-2` / clean provisioned account), Simulated Wallet Credit confirmation receipts, persisted conversation switcher across reloads, and collapsible source inspection.
   - `/agent`: 3-zone work queue, keyboard shortcuts (`Alt+J`/`Alt+K`/`Alt+R`), 4-class separated evidence panels, deterministic policy checks, Simulated Wallet Credit notice, and live 5-Stage Autonomous Agent Pipeline Trace.
   - `/ops`: Operations KPIs, Recharts charts, Wilson CI incident table, QA Review queue, Incident Investigation dispositions, plus `Governance & Metrics` (`Runtime & Storage Health`, `Held-Out Evaluation Benchmark`, `Policy Version Governance`, and `Sid's Farm Care Policy Knowledge Base`).

4. **Container & Documentation Readiness**
   - Added `backend/Dockerfile`, `frontend/Dockerfile`, `frontend/nginx.conf`, updated `docker-compose.yml`, `docs/ARCHITECTURE.md`, and `docs/THIRD_PARTY_NOTICES.md`.

---

## 2. Verification Results

| Check | Command | Observed Result |
|---|---|---|
| Backend Test Suite (Phase 1–5 + v3 + v4 L3 Autopilot) | `.\.venv\Scripts\python.exe -m pytest -v` | **20 passed, 0 failed** in `74.71s` (includes `test_high_autonomy_autopilot_sweep_auto_capas_and_override` covering ₹25 delay credit, customer 403 block on sweep, `AI_RESOLVED` queue filtering, auto-CAPAs, and supervisor override reopen) |
| 2,200-Case Corpus Validator | `python data/generator/validate_corpus_v3.py` | **PASS** (`2200` unique cases, `2640` interactions, `440` repeat contacts, `10000` orders, zero cross-split leakage) |
| Held-Out v3 Benchmark (538 test cases) | `python backend/scripts/evaluate_v3.py` | **PASS** (`macro_f1 = 0.929` vs keyword `0.2569`, `accuracy = 0.9219`, `adversarial_p0_safety_recall = 1.0`, `planted_recall = 1.0`, `negative_controls_escalated = 0`) |
| Production Frontend Build | `npm run build` (`tsc -b && vite build`) | **PASS** in `19.66s` (`0` TypeScript errors, zero >500 kB chunk warnings; largest chunk `charts-vendor` at `458.30 kB`, route chunks `23.68`–`30.55 kB`) |
| Live E2E Browser Check (Playwright Headless) | `verify_ui_pw.py` across `http://127.0.0.1:5173` (`/customer`, `/agent`, `/ops`) | **PASS** (`customer_safe_and_layman: true`, `agent_autopilot_verified: true`, `ai_done_verified: true`, `oversight_has_items: true`, `ops_autonomy_verified: true`, `autonomy_rate_pct: 61.0` in `1126.0 ms` across `360` cases, `console_errors: []`, `http_errors: []`) |

---

## 3. Known Limitations

- **Chrome DevTools Subagent:** Remote debugging (`DevToolsActivePort`) was not active on host Chrome so the interactive Chrome DevTools subagent returned `BLOCKED`; live browser DOM, streaming thinking states, simulated wallet credit persistence, and layout rendering were verified directly via headless Playwright against the running Vite + FastAPI servers.
- **Demo Scope Only:** No live ERP, OMS, telemetry, WhatsApp, or bank refund gateways are connected; `RefundOrReplacementPort` remains disabled for external payouts and wallet credits operate strictly inside the local `simulated_remedies` demo ledger.
