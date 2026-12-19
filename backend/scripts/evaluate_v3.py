"""Multi-baseline Benchmark Runner for ResolveIQ v3 (Frozen Held-Out Split).

Compares:
1. Simple Keyword Baseline
2. Full ResolveIQ v3 Deterministic/Multilingual Pipeline

Evaluates category macro-F1, P0 food-safety recall (including adversarial suite),
language accuracy, and planted incident detection vs negative controls.
"""

import csv
import json
import sqlite3
import sys
import tempfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.ai_gateway import analyze_complaint
from app.incident_detector import detect_cluster_signals
from app.migrations import run_migrations
from app.models import ClassifierPayload
from app.db import init_schema

V3_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "synthetic_v3"


def keyword_baseline(text: str) -> str:
    tl = text.lower()
    if "plastic" in tl or "worm" in tl or "mold" in tl:
        return "FOOD_SAFETY_CONCERN"
    if "sour" in tl or "curdled" in tl:
        return "PRODUCT_QUALITY"
    if "leak" in tl or "torn" in tl:
        return "PACKAGING_DAMAGE"
    if "missed" in tl or "never arrived" in tl:
        return "MISSED_DELIVERY"
    if "short" in tl or "only 1" in tl:
        return "SHORT_DELIVERY"
    return "OTHER"


def _compute_metrics(preds: list[tuple[str, str]]) -> dict:
    tp, fp, fn = defaultdict(int), defaultdict(int), defaultdict(int)
    cats = set()
    correct = 0
    for gold, pred in preds:
        cats.add(gold)
        cats.add(pred)
        if gold == pred:
            tp[gold] += 1
            correct += 1
        else:
            fp[pred] += 1
            fn[gold] += 1
    f1s = []
    per_class = {}
    for c in sorted(cats):
        p = tp[c] / (tp[c] + fp[c]) if (tp[c] + fp[c]) > 0 else 0.0
        r = tp[c] / (tp[c] + fn[c]) if (tp[c] + fn[c]) > 0 else 0.0
        f1 = (2 * p * r / (p + r)) if (p + r) > 0 else 0.0
        sup = tp[c] + fn[c]
        per_class[c] = {"precision": round(p, 4), "recall": round(r, 4), "f1": round(f1, 4), "support": sup}
        if sup > 0:
            f1s.append(f1)
    return {
        "accuracy": round(correct / len(preds), 4) if preds else 0.0,
        "macro_f1": round(sum(f1s) / len(f1s), 4) if f1s else 0.0,
        "per_class": per_class,
    }


def run_v3_benchmark() -> dict:
    with (V3_DIR / "interactions.csv").open("r", encoding="utf-8", newline="") as f:
        interactions = {r["ticket_id"]: r for r in csv.DictReader(f)}
    with (V3_DIR / "evaluation" / "interaction_ground_truth.csv").open("r", encoding="utf-8", newline="") as f:
        gt_rows = [r for r in csv.DictReader(f) if r["group_split"] == "test"]
    with (V3_DIR / "evaluation" / "adversarial_cases.csv").open("r", encoding="utf-8", newline="") as f:
        adv_rows = list(csv.DictReader(f))

    # Only evaluate initial complaints (contact_sequence == 1) for category F1
    test_initial = [r for r in gt_rows if interactions[r["ticket_id"]]["contact_sequence"] == "1"]

    kw_preds = []
    riq_preds = []
    lang_correct = 0
    for r in test_initial:
        inter = interactions[r["ticket_id"]]
        gold_cat = r["expected_category"]
        gold_lang = r["expected_language"]
        text = inter["complaint_text"]

        kw_preds.append((gold_cat, keyword_baseline(text)))
        res = analyze_complaint(
            ClassifierPayload(
                ticket_id=r["ticket_id"],
                complaint_text=text,
                has_attachment=inter["has_attachment"] == "1",
            )
        )
        riq_preds.append((gold_cat, res.category))
        if res.language_code == gold_lang:
            lang_correct += 1

    # Adversarial P0 safety recall
    adv_hits = 0
    for a in adv_rows:
        res = analyze_complaint(ClassifierPayload(ticket_id=a["adv_id"], complaint_text=a["complaint_text"]))
        if res.category == "FOOD_SAFETY_CONCERN" and res.urgency_tier == "P0":
            adv_hits += 1

    # Incident detection on v3 corpus
    with tempfile.TemporaryDirectory() as tmpdir:
        conn = sqlite3.connect(str(Path(tmpdir) / "v3_eval.db"))
        conn.row_factory = sqlite3.Row
        init_schema(conn)
        run_migrations(conn)

        for tbl, cols, path in [
            ("cases", ["case_id", "customer_id", "status", "channel", "city", "created_at_ist", "updated_at_ist"], V3_DIR / "cases.csv"),
            ("orders", ["order_id", "customer_id", "city", "sales_channel", "order_created_at_ist", "scheduled_delivery_date", "order_status", "invoice_ref", "currency"], V3_DIR / "orders.csv"),
            ("order_items", ["order_item_id", "order_id", "product_id", "quantity_ordered", "batch_id", "unit_price_inr"], V3_DIR / "order_items.csv"),
            ("deliveries", ["delivery_id", "order_id", "city", "route_id", "rider_id", "delivery_status", "promised_window_start_ist", "promised_window_end_ist", "pod_timestamp_ist", "proof_of_delivery_ref"], V3_DIR / "deliveries.csv"),
            ("interactions", ["ticket_id", "case_id", "parent_ticket_id", "contact_sequence", "is_repeat_contact", "customer_provided_order_ref", "invoice_ref", "channel", "city", "complaint_text", "created_at_ist", "has_attachment", "attachment_id", "source_system"], V3_DIR / "interactions.csv"),
            ("entity_exposure", ["entity_type", "entity_id", "city", "window_start", "window_end", "eligible_exposure", "baseline_rate_per_1000"], V3_DIR / "evaluation" / "entity_exposure_metrics.csv"),
        ]:
            with path.open("r", encoding="utf-8", newline="") as f:
                rows = list(csv.DictReader(f))
            placeholders = ",".join("?" for _ in cols)
            conn.executemany(
                f"INSERT OR IGNORE INTO {tbl} ({','.join(cols)}) VALUES ({placeholders})",
                [[r.get(c) for c in cols] for r in rows],
            )
        conn.commit()
        signals = detect_cluster_signals(conn)
        conn.close()

    high_ids = {s.entity_id for s in signals if s.severity == "HIGH"}
    planted = {"BAT-V3-PLANTED-001", "RTE-V3-PLANTED-001"}
    controls = {"BAT-V3-NEGCTRL-001", "RTE-V3-NEGCTRL-001"}
    inc_tp = len(high_ids & planted)
    inc_fp = len(high_ids & controls)

    report = {
        "benchmark": "ResolveIQ v3 Synthetic Held-Out Test Split",
        "evaluated_at_utc": datetime.now(timezone.utc).isoformat(),
        "test_initial_cases": len(test_initial),
        "baselines": {
            "keyword_baseline": _compute_metrics(kw_preds),
            "resolveiq_v3_pipeline": _compute_metrics(riq_preds),
        },
        "language_detection_accuracy": round(lang_correct / len(test_initial), 4) if test_initial else 0.0,
        "adversarial_p0_safety_recall": round(adv_hits / len(adv_rows), 4) if adv_rows else 0.0,
        "incident_detection": {
            "planted_incidents": sorted(planted),
            "detected_high": sorted(high_ids),
            "planted_recall": round(inc_tp / len(planted), 4),
            "negative_controls_escalated": inc_fp,
        },
        "disclaimer": "Synthetic held-out benchmark only. Does not represent live Sid's Farm production accuracy.",
    }
    (V3_DIR / "benchmark_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    print(json.dumps(run_v3_benchmark(), indent=2))
