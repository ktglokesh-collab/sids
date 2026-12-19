# ResolveIQ Synthetic Benchmark Data Card v1.0

## Purpose
A deterministic, relational, synthetic benchmark for the Sid's Farm PS2 competition prototype. It is designed for workflow, UX, connector, policy-engine, audit and incident-detection demonstration. It is **not** a statistical representation of Sid's Farm's live complaint distribution and is **not** a production model-training corpus.

## Composition
- 400 ticket interactions representing 360 underlying cases and 40 repeat contacts.
- 213 distinct customer identities referenced by tickets; all are synthetic.
- 360 orders and deliveries with linked order-line, product, batch, route and rider records.
- 181 attachment descriptors. These are descriptors/placeholders only: no image pixels are included. Vision/OCR accuracy is therefore **not evaluated** by this pack.
- Ten complaint categories derived from the PS2 examples and reasonable dairy-service extensions. Category proportions are intentionally designed for coverage and must not be interpreted as real prevalence.
- English, Telugu, Hindi, transliterated forms and code-mixed Telugu-English. Language proportions are illustrative.
- Four markets appear to exercise multi-city configuration; this is not a claim about current service coverage or volume.

## Files and safe use
- `inference_input.csv`: safe intake event payload; excludes gold labels and pre-resolved context, but contains identifiers needed by the application workflow.
- `classifier_payload.csv`: strict classifier allowlist containing only the synthetic ticket correlation ID, raw complaint text and attachment-presence flag. The correlation ID is metadata only; do not put order/customer identifiers in the model prompt. In a real deployment, pass private attachment references only through an approved vision connector and do not include raw PII unless explicitly approved.
- `demo_context_lookup_responses.csv`: synthetic responses from a mocked context connector. Use only after classification/ingestion in the simulated enrichment stage; never use it as classifier input.
- `evaluation/ticket_ground_truth.csv`: gold labels and grouped split. Keep out of the inference path.
- `evaluation/incident_ground_truth.csv` and `evaluation/entity_exposure_metrics.csv`: planted positive incidents, negative control and denominators. Keep hidden during blind detection runs.
- `configuration/demo_policy_rules.csv`: illustrative rules only, **not Sid's Farm policy**.
- `attachments_manifest.csv`: evidence descriptors only; no actual image files.

## Split and leakage control
- Train: 262 interactions; validation: 33; test: 105.
- Repeat contacts for the same underlying case share a split.
- Planted incident entities are assigned to the test evaluation.
- Use `classifier_payload.csv` for text classification and language tests. Use `inference_input.csv` for event ingestion and deterministic order lookup. Do not pass `complaint_category_input`, `expected_*`, `group_split`, customer/order/invoice references, city-specific private identifiers, pre-resolved entity IDs or incident labels into the model.
- For cross-ticket incident evaluation, do not reveal exposure metrics or incident ground truth to the detector.

## What can be claimed
Can report: relational integrity, workflow completion, deterministic rule correctness against the demo rule pack, performance on the authored synthetic holdout, planted-signal detection, UI and RBAC behaviour.

Cannot report: real Sid's Farm complaint prevalence, production accuracy, official refund compliance, image/OCR accuracy, actual handling-time savings, causal root cause, actual customer-retention improvement or realised ROI.

## Known synthetic incidents
Three planted positive associations (one batch, one route, one rider) plus one negative-control batch. These represent **signals for investigation**, not confirmed product defects, route faults or rider misconduct.

## Provenance
All generated records are synthetic and created for this project. No real customer, farmer, employee, supplier, order, or delivery-partner personal data is included.
