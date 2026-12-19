# ResolveIQ Security & Privacy Threat Model

## 1. Assets & Trust Boundaries
- **Customer PII:** Masked phone/email, order IDs, delivery addresses. Never sent to `ai_gateway.analyze_complaint` (enforced by `ClassifierPayload`).
- **Private Attachments:** Stored in `backend/private_uploads/` outside web root; magic-byte verified via Pillow, EXIF-stripped, size-capped (5 MB), decompression-bomb guarded (`MAX_IMAGE_PIXELS=12M`), accessed via RBAC + short-lived HMAC-SHA256 signed tokens.
- **Policy & Financial Boundaries:** `RefundOrReplacementPort` is strictly disabled in demo mode; `OutboundMessagePort` records `SIMULATED_SENT`.

## 2. Mitigated Threats
- **IDOR:** Customer endpoints enforce `X-Customer-Id` ownership checks on cases and attachments (`403 Forbidden`).
- **Role Bypass:** Server-side RBAC restricts `/api/v1/incidents` to `OPS_MANAGER`/`QA_REVIEWER`/`ADMIN` and `/qa-conclusion` to `QA_REVIEWER`/`ADMIN`.
- **Prompt Injection:** `ClassifierPayload` strips all system/order/gold fields; food-safety cues trigger conservative `P0` escalation regardless of injected text.
- **Concurrent Overwrites & Retries:** `expected_case_version` returns `409 Conflict` on stale updates; `Idempotency-Key` prevents duplicate decisions.
- **Audit Integrity:** `audit_events` is append-only.
