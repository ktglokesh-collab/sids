# ResolveIQ — Engineering Pack v1.1

Prepared for Sid's Farm Problem Statement 2: Customer Complaint Triage and Refund Decisions.

## Contents

1. `ResolveIQ_PRD_v1.1_Five_Phases.docx` — updated implementation-grade PRD with five explicit product delivery phases, four-day competition mapping, and five post-competition deployment gates.
2. `ResolveIQ_Synthetic_Benchmark_400_Tickets_v1.0.zip` — relational synthetic 400-interaction benchmark, data card, dictionary, validation script, demo fixtures and evaluation-only ground truth.
3. `ResolveIQ_Architecture_Pack_v1.0.zip` — editable diagrams.net architecture master plus Mermaid, Graphviz, SVG and PNG data-flow diagrams.

## Five product delivery phases

1. Foundation and trusted data plane.
2. Complaint understanding and context enrichment.
3. Governed decisioning and role-specific resolution.
4. Operational intelligence and corrective action.
5. Validation, hardening and pilot readiness.

The four-day competition sprint compresses these phases. It does not remove dependencies or imply that a competition demo is production-ready.

## Important evidence boundary

- No Sid's Farm private customer or operational data is included.
- The 400 ticket interactions are authored synthetic fixtures, representing 360 cases and 40 repeat contacts. They are not a statistical representation of Sid's Farm's complaint prevalence.
- The synthetic pack includes attachment descriptors only; it does not include image pixels. It cannot support image classification or OCR accuracy claims.
- Demo policy rules are illustrative. Production decisioning requires Sid's Farm's authoritative policy master and effective dates.
- The architecture is a proposal. Sid's Farm's actual CRM/helpdesk, order management, QA/QMS and integration contracts must be confirmed during discovery.
- Metrics and financial scenarios in the PRD are proposed targets and sensitivity illustrations, not realised Sid's Farm results or ROI.
- Planted batch, route and rider associations are investigation signals, not proven defects, causes or misconduct.

## Recommended reading order

1. Read the PRD executive recommendation and current-state evidence sections.
2. Review role interfaces, permissions, autonomy controls and the five-phase delivery plan.
3. Open the editable architecture in diagrams.net.
4. Read the synthetic data card and README before using the benchmark.
5. Run `validate_synthetic_data.py` to verify referential integrity and split discipline.

## Production gate

Do not enable live write-back, financial actions or automated customer decisions until Sid's Farm confirms the authoritative policy, systems of record, API/data access, security/privacy constraints and approval authorities.
