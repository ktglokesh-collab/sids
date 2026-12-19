"""Blind evaluation script for ResolveIQ on the synthetic held-out test split."""

import csv
import json
from collections import defaultdict
from pathlib import Path
import tempfile

from app.ai_gateway import analyze_complaint
from app.db import DEFAULT_SYNTHETIC_DIR, get_connection, seed_synthetic_data
from app.incident_detector import detect_cluster_signals
from app.models import ClassifierPayload


def run_evaluation(synthetic_dir: Path = DEFAULT_SYNTHETIC_DIR) -> dict:
    # 1. Load classifier_payload.csv (strictly ticket_id, complaint_text, has_attachment)
    with (synthetic_dir / "classifier_payload.csv").open("r", encoding="utf-8-sig", newline="") as f:
        payloads = {r["ticket_id"]: r for r in csv.DictReader(f)}

    # 2. Load ticket_ground_truth.csv ONLY for evaluation scoring after inference
    with (synthetic_dir / "evaluation" / "ticket_ground_truth.csv").open(
        "r", encoding="utf-8-sig", newline=""
    ) as f:
        gt_rows = [r for r in csv.DictReader(f) if r["group_split"] == "test"]

    tp = defaultdict(int)
    fp = defaultdict(int)
    fn = defaultdict(int)
    categories = set()

    for gt in gt_rows:
        tid = gt["ticket_id"]
        gold = gt["expected_category"]
        categories.add(gold)
        raw = payloads[tid]
        pred = analyze_complaint(
            ClassifierPayload(
                ticket_id=tid,
                complaint_text=raw["complaint_text"],
                has_attachment=raw["has_attachment"].strip().lower() == "true",
            )
        ).category
        categories.add(pred)
        if pred == gold:
            tp[gold] += 1
        else:
            fp[pred] += 1
            fn[gold] += 1

    per_class = {}
    f1s = []
    for cat in sorted(categories):
        p = tp[cat] / (tp[cat] + fp[cat]) if (tp[cat] + fp[cat]) > 0 else 0.0
        r = tp[cat] / (tp[cat] + fn[cat]) if (tp[cat] + fn[cat]) > 0 else 0.0
        f1 = (2 * p * r / (p + r)) if (p + r) > 0 else 0.0
        per_class[cat] = {
            "precision": round(p, 4),
            "recall": round(r, 4),
            "f1": round(f1, 4),
            "support": tp[cat] + fn[cat],
        }
        if (tp[cat] + fn[cat]) > 0:
            f1s.append(f1)

    macro_f1 = round(sum(f1s) / len(f1s), 4) if f1s else 0.0
    food_safety_recall = per_class.get("FOOD_SAFETY_CONCERN", {}).get("recall", 0.0)

    # 3. Evaluate incident detection blindly on a fresh temp DB
    with tempfile.TemporaryDirectory() as tmpdir:
        conn = get_connection(Path(tmpdir) / "eval.db")
        seed_synthetic_data(conn, synthetic_dir)
        signals = detect_cluster_signals(conn)
        conn.close()

    high_ids = {s.entity_id for s in signals if s.severity == "HIGH"}
    with (synthetic_dir / "evaluation" / "incident_ground_truth.csv").open(
        "r", encoding="utf-8-sig", newline=""
    ) as f:
        inc_gt = list(csv.DictReader(f))

    planted = {r["entity_id"] for r in inc_gt if r["expected_detection"] == "INVESTIGATE"}
    controls = {r["entity_id"] for r in inc_gt if r["expected_detection"] == "DO_NOT_ESCALATE"}

    inc_tp = len(high_ids & planted)
    inc_fp = len(high_ids - planted)
    inc_prec = round(inc_tp / len(high_ids), 4) if high_ids else 0.0
    inc_rec = round(inc_tp / len(planted), 4) if planted else 0.0

    return {
        "benchmark": "ResolveIQ Synthetic PS2 Benchmark (Held-Out Test Split)",
        "test_interactions": len(gt_rows),
        "macro_f1": macro_f1,
        "food_safety_recall": food_safety_recall,
        "per_class": per_class,
        "incident_detection": {
            "planted_signals": sorted(planted),
            "detected_high": sorted(high_ids),
            "negative_controls_escalated": sorted(high_ids & controls),
            "precision": inc_prec,
            "recall": inc_rec,
            "false_positives": inc_fp,
        },
        "note": "Synthetic benchmark results only; not production Sid's Farm accuracy.",
    }


if __name__ == "__main__":
    print(json.dumps(run_evaluation(), indent=2))
