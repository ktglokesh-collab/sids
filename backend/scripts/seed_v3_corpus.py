"""Bulk loader to seed the 2,200-case ResolveIQ v3 synthetic corpus into SQLite."""

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db import DEFAULT_DB_PATH, get_connection, init_schema, seed_synthetic_data

V3_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "synthetic_v3"


def load_v3_into_db(db_path: Path = DEFAULT_DB_PATH) -> dict[str, int]:
    conn = get_connection(db_path)
    seed_synthetic_data(conn)  # Preserve base demo accounts & rules
    init_schema(conn)

    def _rows(p: Path) -> list[dict[str, str]]:
        with p.open("r", encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))

    specs = [
        ("customers", ["customer_id", "display_name", "phone_masked", "email", "city", "area", "default_route_id", "preferred_language", "customer_segment", "synthetic_record"], V3_DIR / "customers.csv"),
        ("products", ["product_id", "product_name", "handling_class", "synthetic_record"], V3_DIR / "products.csv"),
        ("batches", ["batch_id", "product_id", "city", "production_date", "qa_status", "synthetic_record"], V3_DIR / "batches.csv"),
        ("routes", ["route_id", "city", "service_zone", "synthetic_record"], V3_DIR / "routes.csv"),
        ("riders", ["rider_id", "city", "display_name", "synthetic_record"], V3_DIR / "riders.csv"),
        ("orders", ["order_id", "customer_id", "city", "sales_channel", "order_created_at_ist", "scheduled_delivery_date", "order_status", "invoice_ref", "currency", "synthetic_record"], V3_DIR / "orders.csv"),
        ("order_items", ["order_item_id", "order_id", "product_id", "quantity_ordered", "batch_id", "unit_price_inr", "synthetic_record"], V3_DIR / "order_items.csv"),
        ("dispatches", ["dispatch_id", "order_id", "dispatch_location", "dispatched_at_ist", "source_system", "synthetic_record"], V3_DIR / "dispatches.csv"),
        ("dispatch_items", ["dispatch_item_id", "dispatch_id", "order_item_id", "batch_id", "quantity_dispatched", "synthetic_record"], V3_DIR / "dispatch_items.csv"),
        ("deliveries", ["delivery_id", "order_id", "city", "route_id", "rider_id", "delivery_status", "promised_window_start_ist", "promised_window_end_ist", "pod_timestamp_ist", "proof_of_delivery_ref", "synthetic_record"], V3_DIR / "deliveries.csv"),
        ("cases", ["case_id", "customer_id", "status", "channel", "city", "created_at_ist", "updated_at_ist", "synthetic_record"], V3_DIR / "cases.csv"),
        ("interactions", ["ticket_id", "case_id", "parent_ticket_id", "contact_sequence", "is_repeat_contact", "customer_provided_order_ref", "invoice_ref", "channel", "city", "complaint_text", "created_at_ist", "has_attachment", "attachment_id", "source_system", "synthetic_record"], V3_DIR / "interactions.csv"),
        ("entity_exposure", ["entity_type", "entity_id", "city", "window_start", "window_end", "eligible_exposure", "baseline_rate_per_1000"], V3_DIR / "evaluation" / "entity_exposure_metrics.csv"),
    ]

    conn.execute("BEGIN")
    try:
        for tbl, cols, path in specs:
            rows = _rows(path)
            placeholders = ",".join("?" for _ in cols)
            conn.executemany(
                f"INSERT OR IGNORE INTO {tbl} ({','.join(cols)}) VALUES ({placeholders})",
                [[r.get(c) or None if c == "parent_ticket_id" else r.get(c) for c in cols] for r in rows],
            )
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
    summary = {
        "customers": conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0],
        "orders": conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0],
        "cases": conn.execute("SELECT COUNT(*) FROM cases").fetchone()[0],
        "interactions": conn.execute("SELECT COUNT(*) FROM interactions").fetchone()[0],
    }
    conn.close()
    return summary


if __name__ == "__main__":
    import json
    print(json.dumps(load_v3_into_db(), indent=2))
