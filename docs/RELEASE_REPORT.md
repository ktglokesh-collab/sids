# ResolveIQ v4 — Release Report (Sid's Farm Care Concept Demo)

**Date:** 2026-12-20  
**Mode:** 100% local end-to-end execution with `DEMO DATA` / `SIMULATED CONNECTOR`

---

## 1. Production Capabilities & Architecture

1. **5-Stage Streaming Autonomous Intake, Policy KB & Simulated Wallet Credits (`backend/app/agentic_orchestrator.py`, `policy_kb.py`, `ai_gateway.py`)**
   - Supports synchronous `POST /api/v1/customer/chat` and live NDJSON streaming `POST /api/v1/customer/chat/stream` emitting step-by-step progress events (`session_history`, `understanding`, `current_order`, `policy_check`, `remedy_and_llm`):
     1. Pulls older ticket history (`chat_sessions`, `chat_messages`, prior `cases`) and threads repeat contacts (`contact_sequence += 1`).
     2. Preserves verbatim multilingual customer wording (`en`, `te`, `hi`, `te-Latn`, `hi-Latn`, `te-en`).
     3. Queries typed connector ports (`CustomerLookupPort`, `OrderLookupPort`, `DispatchLookupPort`, `BatchTraceabilityPort`, `DeliveryLookupPort`) and writes immutable SHA-256 `source_context_snapshots`.
     4. Checks Sid's Farm Care Policy KB (`SIDS_FARM_POLICY_KB`: `POL-WALLET-01`, `POL-PHOTO-01`, `POL-AREA-02`, `POL-SAFETY-01`, `POL-VARIATION-01`, `POL-SUB-01`, `POL-LAB-01`, `POL-PARTNER-01`) alongside `policy_rules` and area/batch peers.
     5. Issues an automatic **Simulated Wallet Credit** (`SIMULATED_WALLET_CREDIT`, recorded in `simulated_remedies` with duplicate-order guard) on verified clean-account missed/short drops (`NOT_DELIVERED`) or photo-backed packaging/wrong-item claims `<= INR 250` while keeping raw `RefundOrReplacementPort` disabled for live payment gateways, and synthesizes helpful grounded replies via Gemini 2.5 Flash (when `X-Gemini-Key` / `GEMINI_API_KEY` is provided) or grounded local concierge fallback.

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
| Backend Test Suite (Phase 1–5 + v3 + v4) | `.\.venv\Scripts\python.exe -m pytest -v` | **19 passed, 0 failed** (covers RBAC, IDOR, ports, optimistic locking, session persistence, repeat threading, 5-stage trace, runtime telemetry, 2,200-case loader, policy KB, NDJSON streaming, and clean-account simulated wallet credit) |
| 2,200-Case Corpus Validator | `python data/generator/validate_corpus_v3.py` | **PASS** (`2200` unique cases, `2640` interactions, `440` repeat contacts, `10000` orders, zero cross-split leakage) |
| Held-Out v3 Benchmark (538 test cases) | `python backend/scripts/evaluate_v3.py` | **PASS** (`macro_f1 = 0.929` vs keyword `0.2569`, `accuracy = 0.9219`, `adversarial_p0_safety_recall = 1.0`, `planted_recall = 1.0`, `negative_controls_escalated = 0`) |
| Production Frontend Build | `npm run build` (`tsc -b && vite build`) | **PASS** (`0` TypeScript errors, zero >500 kB chunk warnings; largest chunk `charts-vendor` at `458.30 kB`, route chunks `22.16`–`28.95 kB`) |
| Live E2E Browser Check (Playwright Headless) | `verify_ui_pw.py` across `http://127.0.0.1:5173` (`/customer`, `/ops`) | **PASS** (`has_wallet_credit: true`, `persisted_refund: true`, `has_kb: true`, `console_errors: []`, `http_errors: []`) |

---

## 3. Known Limitations

- **Chrome DevTools Subagent:** Remote debugging (`DevToolsActivePort`) was not active on host Chrome so the interactive Chrome DevTools subagent returned `BLOCKED`; live browser DOM, streaming thinking states, simulated wallet credit persistence, and layout rendering were verified directly via headless Playwright against the running Vite + FastAPI servers.
- **Demo Scope Only:** No live ERP, OMS, telemetry, WhatsApp, or bank refund gateways are connected; `RefundOrReplacementPort` remains disabled for external payouts and wallet credits operate strictly inside the local `simulated_remedies` demo ledger.
