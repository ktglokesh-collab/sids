# ResolveIQ v3 — Release Report

**Date:** 2026-12-19  
**Mode:** Complete local end-to-end implementation with `DEMO DATA` / `SIMULATED CONNECTOR`

---

## 1. What Was Built

1. **Additive Database Migrations & Typed Connector Ports (`backend/app/migrations.py`, `backend/app/ports.py`, `backend/app/adapters/synthetic_demo.py`)**
   - Added `version` optimistic locking on `cases`, `policy_versions` (with `DEMO_ONLY` and `PUBLIC_REFERENCE_ONLY` snapshot tracking the 22 July 2026 public refund page conflict), `dispatches`, `dispatch_items`, `source_context_snapshots`, `attachments_storage`, `qa_conclusions`, `incident_investigations`, `idempotency_keys`, and SQLite join indexes.
   - Implemented all 9 typed ports (`CustomerLookupPort`, `OrderLookupPort`, `DispatchLookupPort`, `BatchTraceabilityPort`, `DeliveryLookupPort`, `RouteRiderLookupPort`, `PolicySourcePort`, `OutboundMessagePort`, `RefundOrReplacementPort`) with `SyntheticDemoAdapter`. `RefundOrReplacementPort` is strictly disabled in demo mode; `OutboundMessagePort` records `SIMULATED_SENT`.

2. **Secure Attachments, Multilingual Understanding, Deterministic Policy & Statistical Incidents**
   - `backend/app/attachments.py`: Pillow magic-byte validation, 5 MB cap, 12 MP decompression-bomb guard, EXIF stripping, 320px thumbnailing, private storage (`backend/private_uploads/`), and HMAC-SHA256 signed access tokens.
   - `backend/app/ai_gateway.py`: Extended `UnderstandingResult` with `urgency_tier` (`P0..P3`), `order_identifier_candidates`, `product_mentions`, `safety_cues`, `evidence_available`, `evidence_missing`, `uncertainties`, and `reason_codes` while preserving original customer wording.
   - `backend/app/policy_engine.py`: Added structured `PolicyCheck` objects and explicit outcomes (`DEMO_POLICY_ONLY`, `QA_REVIEW_REQUIRED`, `INSUFFICIENT_EVIDENCE`, `POLICY_NOT_CONFIGURED`, `CONFLICTING_RULES`, `NOT_ELIGIBLE`).
   - `backend/app/incident_detector.py`: Added 95% Wilson score confidence intervals (`ci_low_per_1000`, `ci_high_per_1000`), `INSUFFICIENT_VOLUME` guardrails, and human investigation/disposition workflows (`CONFIRMED_OPERATIONAL_ISSUE`, `NOT_SUBSTANTIATED`, `MORE_EVIDENCE_REQUIRED`, `QA_ESCALATED`, `CLOSED_WITH_MONITORING`).

3. **Three Primary Web Routes (`frontend/src/`)**
   - `/customer`: Calm editorial intro + Phone Device Frame on desktop (collapsing to full-screen mobile chat), quick-start dairy prompts, image upload with preview/remove, human handoff button, and customer-safe case status.
   - `/agent`: 3-zone workspace with backend search/filter/sort/counts, 4-class separated evidence (`Customer Claim`, `Visual Observation`, `Source-System Facts`, `Human QA Conclusion`), policy check breakdown, and optimistic-locked (`409` guarded) `decision-v3` actions.
   - `/ops`: Control Tower with `Operations`, `QA Review`, and `Incident Investigation` tabs, KPI definitions/denominators, Recharts rate/trend charts, Wilson CIs, human QA checklist, and incident dispositions.

4. **2,200-Case Reproducible Synthetic Corpus (`data/generator/generate_corpus.py`, `data/synthetic_v3/`)**
   - Seed `20261219`, generator `3.0.0`: 2,200 unique cases, 2,640 interactions (440 repeat contacts), 10,000 orders/order-items/dispatches/deliveries, 5 deterministic watermarked PNG assets, and zero cross-split customer/case leakage (`validate_corpus_v3.py` PASS).

---

## 2. Verification Results

| Check | Command | Result |
|---|---|---|
| Backend Test Suite | `.\.venv\Scripts\python.exe -m pytest -v` | **15 passed, 0 failed** (12 Phase 1–5 + 3 v3 security/contract/locking/disposition tests) |
| 400-Ticket Baseline Validator | `validate_synthetic_data.py` | **PASS** (400 interactions, 360 cases) |
| 2,200-Case Corpus Validator | `validate_corpus_v3.py` | **PASS** (2,200 cases, 2,640 interactions, 10,000 orders, zero leakage) |
| Frontend Build | `npm run build` (`tsc -b && vite build`) | **PASS** (0 TypeScript errors) |
| Held-Out v3 Benchmark (538 test cases) | `python scripts/evaluate_v3.py` | Keyword baseline `macro_f1 = 0.2569`; **ResolveIQ v3 `macro_f1 = 0.929`**, `accuracy = 0.9219`, Adversarial P0 recall `1.0`, Planted incident recall `1.0`, Negative controls escalated `0` |
| Live E2E API Flow (`127.0.0.1:8000`) | Live HTTP script (`/ready`, `/customer/chat`, `/evidence`, `/decision-v3`, `/ops/metrics`, `/incidents`) | **PASS** (200 OK across full flow, `SIMULATED_SENT` confirmed) |

---

## 3. Known Limitations & Production Prerequisites

- **Live Browser Screenshots:** Automated Chrome DevTools browser verification could not connect because Chrome remote debugging (`DevToolsActivePort`) was not active on the host; frontend build (`tsc -b && vite build`) and live backend API E2E flow were verified instead.
- **No Live Sid's Farm Connection:** All data is synthetic; `RefundOrReplacementPort` is disabled; `OutboundMessagePort` is simulated. See `docs/PRODUCTION_INTEGRATION_CHECKLIST.md` for pilot requirements.
