# Data dictionary

| File | Grain | Primary key | Relationship |
|---|---|---|---|
| tickets.csv | Full synthetic source fixture (inspection only) | ticket_id | case_id, customer_id, order_id, batch_id, delivery_id |
| classifier_payload.csv | Strict classifier input | ticket_id | complaint_text, has_attachment; no customer/order context or gold labels |
| inference_input.csv | Application ingestion event | ticket_id | Synthetic customer-provided references; not an LLM payload |
| demo_context_lookup_responses.csv | Mock connector response after classification | ticket_id | Synthetic order, delivery, batch, route and rider context |
| customers.csv | Customer | customer_id | orders, tickets |
| orders.csv | Order | order_id | order_items, deliveries |
| order_items.csv | Order line | order_item_id | order_id, product_id, batch_id |
| deliveries.csv | Delivery | delivery_id | order_id, route_id, rider_id |
| products.csv | SKU | product_id | order_items |
| batches.csv | Batch | batch_id | order_items, ticket refs |
| routes.csv | Route | route_id | deliveries and tickets |
| riders.csv | Rider persona | rider_id | deliveries and tickets |
| attachments_manifest.csv | Attachment descriptor | attachment_id | ticket_id |
| evaluation/ticket_ground_truth.csv | Evaluation label | ticket_id | ticket/case; evaluation-only |
| evaluation/incident_ground_truth.csv | Planted incident | incident_id | entity_type/entity_id; evaluation-only |
| evaluation/entity_exposure_metrics.csv | Exposure denominators | entity_type, entity_id | Eligible deliveries for normalized incident-rate tests; evaluation-only |
| evaluation/demo_resolution_outcomes.csv | Expected demo outcome | ticket_id | Illustrative action and rationale; evaluation-only |
| evaluation/adversarial_test_cases.csv | Edge-case test | test_case_id | Scenario and expected safety behaviour; evaluation-only |

`complaint_category_input` is a dataset description field, not a production inference label. `ticket_ground_truth.csv` and `incident_ground_truth.csv` are evaluation-only. Customer names, emails and phone numbers are synthetic placeholders.




## Strict model and data boundary
- `classifier_payload.csv` is the only classifier-facing input: `ticket_id` (correlation metadata), `complaint_text`, and `has_attachment`.
- `inference_input.csv` is the application-ingestion fixture. It can contain customer-provided references and must not be sent wholesale to an LLM.
- `demo_context_lookup_responses.csv` is a post-classification mock connector response; it includes synthetic pre-resolved context and must not be classifier input.
- `tickets.csv` is the full synthetic source fixture and contains category/language labels and pre-resolved entity fields; do not use it in inference.
- `evaluation/` contains gold labels, planted incidents, exposure metrics and adversarial cases; keep it blind during evaluation.
