# ResolveIQ — Phase 5 Evaluation & Limitations Report

> **Evidence Boundary:** All results below were measured on the **synthetic 400-interaction benchmark** (`data/synthetic/`). They demonstrate pipeline behavior, deterministic policy rules, RBAC, and cluster detection; they are **not** production Sid's Farm accuracy, real-world Telugu/Hindi generalization, or realized financial ROI.

## 1. Blind Held-Out Benchmark Results (`test` split = 105 interactions)

Evaluated via `backend/scripts/evaluate_benchmark.py` using `classifier_payload.csv` (`ticket_id`, `complaint_text`, `has_attachment` only) with `local_deterministic_v1`:

- **Macro-F1:** `0.8734` (PRD synthetic target: `>= 0.85`)
- **Food-Safety Concern (`FOOD_SAFETY_CONCERN`):** Precision `1.0000`, Recall `0.8889`, F1 `0.9412` (support: 9)
- **Perfect F1 (`1.0000`)** on `DELAYED_DELIVERY` (13), `PACKAGING_DAMAGE` (17), and `SHORT_DELIVERY` (15)
- **Product Quality (`PRODUCT_QUALITY`):** F1 `0.9167` (support: 22)

### Incident Detection (Planted Signals vs. Negative Control)
- **Planted signals detected (`HIGH / INVESTIGATE`):** `BAT-PLANTED-001`, `RTE-HYD-PLANTED`, `RDR-HYD-PLANTED`
- **Negative controls escalated:** None (`BAT-CONTROL-001` correctly held at `LOW / DASHBOARD_ONLY`)
- **Incident Precision:** `1.0000` | **Incident Recall:** `1.0000` | **False Positives:** `0`

## 2. Automated Test Coverage (`pytest`)
All 5 phases are covered by automated tests (`tests/test_phase1.py` through `tests/test_phase5.py`), verifying:
- Idempotent ingestion, 400 interactions / 360 unique cases, and repeat-contact linkage.
- Strict `ClassifierPayload` boundary (no customer/order/gold leakage).
- Multilingual & code-mixed parsing (`en`, `te`, `te-Latn`, `hi`, `hi-Latn`, `te-en`).
- All 10 policy categories, effective-date selection, natural-variation vs. defect distinction, quick-commerce ownership, and abstention on missing context.
- State-machine enforcement, duplicate-approval prevention, QA-only dispositions, and cross-customer isolation.
- Prompt-injection resistance and low-confidence food-safety escalation.

## 3. Known Limitations & Pilot Readiness Gate
1. **No Image Pixels in Synthetic Pack:** `attachments_manifest.csv` contains descriptors only. Live `GEMINI_API_KEY` vision/OCR works in `ai_gateway.py`, but real-photo accuracy requires a consent-cleared Sid's Farm image corpus.
2. **Demo Auth vs. Production Auth:** Local `X-Role` / `X-Customer-Id` headers must be replaced with OAuth2/OIDC JWT verification before any pilot.
3. **Illustrative Policy & Synthetic Baselines:** `demo_policy_rules.csv` (`DEMO_ASSUMPTION_NOT_OFFICIAL`) and synthetic exposure denominators must be replaced by Sid's Farm's authoritative policy master and historical OMS/delivery baselines during Stage 0 Discovery.
4. **No External Write-Back:** Refunds, payment credits, and customer emails are recorded in the local ledger only; no external payment or CRM write-back is enabled.
