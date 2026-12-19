"""Strict integrity & anti-leakage validator for ResolveIQ v3 synthetic corpus."""

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent.parent / "synthetic_v3"
EVAL_DIR = OUT_DIR / "evaluation"


def _load(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def validate() -> dict:
    errors: list[str] = []

    customers = _load(OUT_DIR / "customers.csv")
    products = _load(OUT_DIR / "products.csv")
    batches = _load(OUT_DIR / "batches.csv")
    routes = _load(OUT_DIR / "routes.csv")
    riders = _load(OUT_DIR / "riders.csv")
    orders = _load(OUT_DIR / "orders.csv")
    order_items = _load(OUT_DIR / "order_items.csv")
    dispatches = _load(OUT_DIR / "dispatches.csv")
    deliveries = _load(OUT_DIR / "deliveries.csv")
    cases = _load(OUT_DIR / "cases.csv")
    interactions = _load(OUT_DIR / "interactions.csv")
    splits = _load(EVAL_DIR / "split_manifest.csv")
    exposures = _load(EVAL_DIR / "entity_exposure_metrics.csv")

    def check_unique(rows: list[dict], key: str, label: str) -> set[str]:
        seen = set()
        for r in rows:
            val = r[key]
            if val in seen:
                errors.append(f"Duplicate {label}.{key}: {val}")
            seen.add(val)
        return seen

    cust_ids = check_unique(customers, "customer_id", "customers")
    prod_ids = check_unique(products, "product_id", "products")
    batch_ids = check_unique(batches, "batch_id", "batches")
    route_ids = check_unique(routes, "route_id", "routes")
    rider_ids = check_unique(riders, "rider_id", "riders")
    order_ids = check_unique(orders, "order_id", "orders")
    case_ids = check_unique(cases, "case_id", "cases")
    check_unique(interactions, "ticket_id", "interactions")

    # Volume checks
    if len(case_ids) < 2000:
        errors.append(f"Expected >= 2000 unique cases, got {len(case_ids)}")
    if len(order_ids) < 8000:
        errors.append(f"Expected >= 8000 orders, got {len(order_ids)}")

    # FK checks
    for o in orders:
        if o["customer_id"] not in cust_ids:
            errors.append(f"Order {o['order_id']} missing customer {o['customer_id']}")
    for oi in order_items:
        if oi["order_id"] not in order_ids:
            errors.append(f"OrderItem {oi['order_item_id']} missing order {oi['order_id']}")
        if oi["product_id"] not in prod_ids:
            errors.append(f"OrderItem {oi['order_item_id']} missing product {oi['product_id']}")
        if oi["batch_id"] not in batch_ids:
            errors.append(f"OrderItem {oi['order_item_id']} missing batch {oi['batch_id']}")
    for d in dispatches:
        if d["order_id"] not in order_ids:
            errors.append(f"Dispatch {d['dispatch_id']} missing order {d['order_id']}")
    for dlv in deliveries:
        if dlv["order_id"] not in order_ids:
            errors.append(f"Delivery {dlv['delivery_id']} missing order {dlv['order_id']}")
        if dlv["route_id"] not in route_ids:
            errors.append(f"Delivery {dlv['delivery_id']} missing route {dlv['route_id']}")
        if dlv["rider_id"] not in rider_ids:
            errors.append(f"Delivery {dlv['delivery_id']} missing rider {dlv['rider_id']}")

    for i in interactions:
        if i["case_id"] not in case_ids:
            errors.append(f"Orphan interaction {i['ticket_id']} for case {i['case_id']}")
        if i["customer_provided_order_ref"] and i["customer_provided_order_ref"] not in order_ids:
            errors.append(f"Interaction {i['ticket_id']} bad order ref {i['customer_provided_order_ref']}")

    # Leakage checks: case_id and customer_id must not span multiple splits
    case_splits = defaultdict(set)
    cust_splits = defaultdict(set)
    for s in splits:
        case_splits[s["case_id"]].add(s["group_split"])
        cust_splits[s["customer_id"]].add(s["group_split"])

    for cid, sp in case_splits.items():
        if len(sp) > 1:
            errors.append(f"Case {cid} leaked across splits: {sp}")
    for cuid, sp in cust_splits.items():
        if len(sp) > 1:
            errors.append(f"Customer {cuid} leaked across splits: {sp}")

    report = {
        "status": "PASS" if not errors else "FAIL",
        "errors": errors,
        "counts": {
            "unique_cases": len(case_ids),
            "interactions": len(interactions),
            "repeat_contacts": sum(1 for i in interactions if i["is_repeat_contact"] == "1"),
            "orders": len(order_ids),
            "order_items": len(order_items),
            "deliveries": len(deliveries),
            "exposure_rows": len(exposures),
        },
        "leakage_checks": {
            "case_split_consistency": all(len(v) == 1 for v in case_splits.values()),
            "customer_split_isolation": all(len(v) == 1 for v in cust_splits.values()),
        },
    }
    (OUT_DIR / "QUALITY_REPORT.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    rep = validate()
    print(json.dumps(rep, indent=2))
    if rep["status"] != "PASS":
        sys.exit(1)
