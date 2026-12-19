# ResolveIQ Synthetic PS2 Benchmark v1.0

**All records are synthetic. This benchmark was authored for the Sid’s Farm PS2 prototype; it was not supplied, approved or validated by Sid’s Farm.**

## Composition
- 400 ticket interactions = 360 underlying complaint cases + 40 repeat-contact interactions.
- 213 synthetic customer identities referenced; 360 synthetic orders and deliveries; 8 products; 62 batches.
- 181 attachment descriptors/placeholders only. No image pixels or photo files are included.
- Ten designed complaint categories; multilingual English, Telugu, Hindi, transliteration and code-mixing.
- Three planted positive incident associations (batch, route, rider) and one negative-control batch. These are investigation signals, not causal findings.
- 25 adversarial scenarios.

## Processing sequence and data boundary
1. Use `inference_input.csv` as the synthetic application-ingestion event fixture. It contains customer-provided references needed to simulate deterministic lookup; **do not send it wholesale to an LLM**.
2. Use `classifier_payload.csv` as the only classifier-facing payload. It contains a synthetic ticket correlation ID, raw complaint text and an attachment-presence flag. The ID is correlation metadata, not semantic context.
3. Only after complaint understanding, use `demo_context_lookup_responses.csv` to simulate a separate commerce/delivery context connector response. Never feed this file to the classifier.
4. Apply `configuration/demo_policy_rules.csv` only for the demo. It is **not Sid’s Farm policy**.
5. Keep all `evaluation/` files out of the application/model path. `ticket_ground_truth.csv`, `incident_ground_truth.csv`, `entity_exposure_metrics.csv`, `demo_resolution_outcomes.csv` and `adversarial_test_cases.csv` are evaluation-only. Do not expose incident labels or exposure denominators during blind detection.
6. `tickets.csv` is a full synthetic source fixture containing labels and pre-resolved context fields. It is for data inspection only and must not be used as model input.

## Validation split
- Train: 262 interactions; validation: 33; test: 105.
- Repeat contacts for the same `case_id` remain in one split.
- All planted incident cases are reserved for test.
- Split by case and protect incident entities against leakage. The 400 rows are a workflow/rules/UX benchmark, not a foundation-model training or fine-tuning corpus.

## Limitations and claim discipline
- Category proportions, language distribution, four-market composition and exposure denominators are designed assumptions, not Sid’s Farm prevalence or baselines.
- No visual corpus: no image classification or OCR accuracy claims.
- Demo policies are illustrative and not production-authoritative.
- Synthetic model/evaluation results cannot be described as Sid’s Farm production accuracy, savings, retention improvement or realised ROI.
- A planted association is an alert candidate only; it does not establish a product defect, root cause or employee fault.

See `DATA_CARD.md`, `DATA_DICTIONARY.md` and `quality_report.json` before using the files.
