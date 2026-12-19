# ResolveIQ v3 — Data Dictionary

- `customers.csv`: `customer_id`, `display_name`, `phone_masked`, `email`, `city`, `area`, `default_route_id`, `preferred_language`, `customer_segment`, `synthetic_record`
- `products.csv`: `product_id`, `product_name`, `handling_class`, `unit_price_inr`, `synthetic_record`
- `batches.csv`: `batch_id`, `product_id`, `city`, `production_date`, `qa_status`, `synthetic_record`
- `routes.csv`: `route_id`, `city`, `service_zone`, `synthetic_record`
- `riders.csv`: `rider_id`, `city`, `display_name`, `synthetic_record`
- `orders.csv`: `order_id`, `customer_id`, `city`, `sales_channel`, `order_created_at_ist`, `scheduled_delivery_date`, `order_status`, `invoice_ref`, `currency`, `synthetic_record`
- `order_items.csv`: `order_item_id`, `order_id`, `product_id`, `quantity_ordered`, `batch_id`, `unit_price_inr`, `synthetic_record`
- `dispatches.csv` & `dispatch_items.csv`: dispatch header and line-level batch/order_item linkage
- `deliveries.csv`: `delivery_id`, `order_id`, `city`, `route_id`, `rider_id`, `delivery_status`, `promised_window_start_ist`, `promised_window_end_ist`, `pod_timestamp_ist`, `proof_of_delivery_ref`, `synthetic_record`
- `cases.csv` & `interactions.csv`: unique underlying cases (`case_id`) and individual contacts (`ticket_id`, `contact_sequence`, `is_repeat_contact`)
- `attachments_manifest.csv` & `images/*.png`: synthetic packaging assets clearly watermarked `SYNTHETIC TEST ASSET`
- `evaluation/*.csv`: held-out ground truth, `entity_exposure_metrics.csv`, `incident_ground_truth.csv`, `adversarial_cases.csv`, `negative_controls.csv`, `split_manifest.csv`
