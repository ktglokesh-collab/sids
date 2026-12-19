# Production Integration Checklist (Sid's Farm Pilot Prerequisites)

1. **Authorized Connectors:** Replace `SyntheticDemoAdapter` in `backend/app/adapters/` with live implementations of `CustomerLookupPort`, `OrderLookupPort`, `DispatchLookupPort`, `BatchTraceabilityPort`, `DeliveryLookupPort`, `RouteRiderLookupPort`, `OutboundMessagePort`, and `RefundOrReplacementPort`.
2. **Official Policy Sign-off:** Replace `DEMO_ONLY` / `PUBLIC_REFERENCE_ONLY` rules in `policy_versions` with an `APPROVED` policy version signed off by Sid's Farm's policy owner (resolving the 22 July 2026 public snapshot discrepancy).
3. **Authentication & Secrets:** Enable SSO/JWT authentication (replacing demo `X-Role` headers), set `DEMO_MODE=false`, and provision `RESOLVEIQ_ATTACHMENT_SECRET` and provider keys in a secrets manager.
4. **PostgreSQL & Object Storage:** Migrate SQLite to PostgreSQL using `db/SCHEMA_V2_REFERENCE.sql` and point `attachments.py` to private encrypted S3/GCS storage.
5. **Human-Adjudicated Pilot Baseline:** Measure live agent AHT and QA accuracy on held-out real tickets before claiming production superiority.
