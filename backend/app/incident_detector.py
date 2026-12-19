"""Phase 4: Normalized Cluster Detection & CAPA Service.

Detects batch, route, and rider operational signals using unique underlying cases
normalized by eligible exposure denominators. Never reads ground-truth labels
and never asserts causal attribution or personnel blame.
"""

import math
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from typing import Optional

from pydantic import BaseModel

_SYNC_LOCK = threading.Lock()

VALID_DISPOSITIONS = {
    "CONFIRMED_OPERATIONAL_ISSUE",
    "NOT_SUBSTANTIATED",
    "MORE_EVIDENCE_REQUIRED",
    "QA_ESCALATED",
    "CLOSED_WITH_MONITORING",
}


def wilson_ci_per_1000(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval for proportion k/n scaled to per-1,000 exposures."""
    if n <= 0:
        return 0.0, 0.0
    p = min(max(k / n, 0.0), 1.0)
    denom = 1.0 + (z * z) / n
    center = p + (z * z) / (2.0 * n)
    margin = z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * n)) / n)
    low = max(0.0, (center - margin) / denom) * 1000.0
    high = min(1.0, (center + margin) / denom) * 1000.0
    return round(low, 2), round(high, 2)


class ClusterSignal(BaseModel):
    entity_type: str  # batch | route | rider
    entity_id: str
    city: Optional[str] = None
    unique_cases: int
    eligible_exposure: int
    observed_rate_per_1000: float
    baseline_rate_per_1000: float
    rate_ratio: float
    rate_difference_per_1000: float = 0.0
    ci_low_per_1000: float = 0.0
    ci_high_per_1000: float = 0.0
    volume_status: str = "SUFFICIENT"  # SUFFICIENT | INSUFFICIENT_VOLUME
    baseline_definition: str = "Peer cohort baseline per 1,000 eligible exposures"
    severity: str  # HIGH | MEDIUM | LOW
    action_required: str  # INVESTIGATE | WATCHLIST | DASHBOARD_ONLY
    affected_case_ids: list[str]
    rationale: str


def detect_cluster_signals(conn: sqlite3.Connection) -> list[ClusterSignal]:
    """Compute exposure-normalized complaint rates across batches, routes, and riders."""
    exposures = conn.execute(
        "SELECT entity_type, entity_id, city, window_start, window_end, eligible_exposure, baseline_rate_per_1000 FROM entity_exposure"
    ).fetchall()

    # Map unique cases per entity with their order scheduled_delivery_date so we align to (e, w)
    batch_cases: dict[str, list[tuple[str, str]]] = {}
    route_cases: dict[str, list[tuple[str, str]]] = {}
    rider_cases: dict[str, list[tuple[str, str]]] = {}

    rows = conn.execute(
        """
        SELECT DISTINCT
            c.case_id,
            o.scheduled_delivery_date,
            oi.batch_id,
            d.route_id,
            d.rider_id
        FROM cases c
        JOIN interactions i ON i.case_id = c.case_id
        LEFT JOIN orders o ON o.order_id = i.customer_provided_order_ref
        LEFT JOIN order_items oi ON oi.order_id = o.order_id
        LEFT JOIN deliveries d ON d.order_id = o.order_id
        WHERE i.contact_sequence = 1
        """
    ).fetchall()

    for r in rows:
        cid = r["case_id"]
        dt = r["scheduled_delivery_date"] or ""
        if r["batch_id"]:
            batch_cases.setdefault(r["batch_id"], []).append((cid, dt))
        if r["route_id"]:
            route_cases.setdefault(r["route_id"], []).append((cid, dt))
        if r["rider_id"]:
            rider_cases.setdefault(r["rider_id"], []).append((cid, dt))

    entity_map = {
        "batch": batch_cases,
        "route": route_cases,
        "rider": rider_cases,
    }

    signals: list[ClusterSignal] = []
    for exp in exposures:
        etype = exp["entity_type"]
        eid = exp["entity_id"]
        w_start = exp["window_start"] or ""
        w_end = exp["window_end"] or "9999-12-31"
        elig = int(exp["eligible_exposure"] or 0)
        baseline = float(exp["baseline_rate_per_1000"] or 0.0)
        if elig <= 0:
            continue

        matched_cases = sorted(
            {
                cid
                for cid, dt in entity_map.get(etype, {}).get(eid, [])
                if (not w_start or dt >= w_start) and (not w_end or dt <= w_end)
            }
        )
        ucount = len(matched_cases)
        rate = round((1000.0 * ucount) / elig, 2)
        ratio = round(rate / baseline, 2) if baseline > 0 else 0.0
        rate_diff = round(rate - baseline, 2)
        ci_low, ci_high = wilson_ci_per_1000(ucount, elig)
        volume_status = "SUFFICIENT" if (elig >= 20 and ucount >= 3) else "INSUFFICIENT_VOLUME"

        # Minimum sample + baseline-ratio guardrails (prevents low-volume false alarms)
        if ucount >= 5 and ratio >= 2.5 and rate_diff >= 5.0:
            severity = "HIGH"
            action = "INVESTIGATE"
            note = (
                f"Pattern detected (associated with {etype} {eid}): {ucount} unique cases across {elig} eligible exposures "
                f"({rate}/1k [95% CI {ci_low}-{ci_high}] vs {baseline}/1k baseline, {ratio}x). Requires QA/Ops investigation; "
                "association is not confirmed root cause or personnel blame."
            )
        elif ucount >= 3 and ratio >= 1.5 and rate_diff >= 2.0:
            severity = "MEDIUM"
            action = "WATCHLIST"
            note = (
                f"Emerging deviation (associated with {etype} {eid}): {ucount} unique cases across {elig} eligible exposures "
                f"({rate}/1k [95% CI {ci_low}-{ci_high}] vs {baseline}/1k baseline). Monitor and corroborate."
            )
        else:
            severity = "LOW"
            action = "DASHBOARD_ONLY"
            note = (
                f"Within baseline/low-volume guardrail ({volume_status}): {ucount} unique cases across {elig} exposures "
                f"({rate}/1k [95% CI {ci_low}-{ci_high}] vs {baseline}/1k baseline). Do not escalate."
            )

        signals.append(
            ClusterSignal(
                entity_type=etype,
                entity_id=eid,
                city=exp["city"],
                unique_cases=ucount,
                eligible_exposure=elig,
                observed_rate_per_1000=rate,
                baseline_rate_per_1000=baseline,
                rate_ratio=ratio,
                rate_difference_per_1000=rate_diff,
                ci_low_per_1000=ci_low,
                ci_high_per_1000=ci_high,
                volume_status=volume_status,
                baseline_definition=(
                    f"Peer {etype} cohort baseline ({w_start or 'all'}..{w_end if w_end != '9999-12-31' else 'current'}) per 1,000 eligible exposures"
                ),
                severity=severity,
                action_required=action,
                affected_case_ids=matched_cases,
                rationale=note,
            )
        )

    severity_rank = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
    signals.sort(key=lambda s: (severity_rank[s.severity], -s.rate_ratio, -s.unique_cases))
    return signals


def sync_and_list_incidents(conn: sqlite3.Connection) -> list[dict]:
    """Deduplicate and sync HIGH/MEDIUM cluster signals into incident_investigations."""
    with _SYNC_LOCK:
        signals = detect_cluster_signals(conn)
        now_iso = datetime.now(timezone.utc).isoformat()
        for s in signals:
            if s.severity not in {"HIGH", "MEDIUM"}:
                continue
            inc_id = f"INC-{s.entity_type.upper()}-{s.entity_id}"
            existing = conn.execute(
                "SELECT * FROM incident_investigations WHERE incident_id = ?", (inc_id,)
            ).fetchone()
            if not existing:
                conn.execute(
                    """
                    INSERT INTO incident_investigations (
                        incident_id, entity_type, entity_id, status, severity,
                        unique_cases, eligible_exposure, observed_rate_per_1000,
                        baseline_rate_per_1000, ci_low, ci_high, created_at_utc, updated_at_utc
                    ) VALUES (?, ?, ?, 'OPEN', ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        inc_id, s.entity_type, s.entity_id, s.severity,
                        s.unique_cases, s.eligible_exposure, s.observed_rate_per_1000,
                        s.baseline_rate_per_1000, s.ci_low_per_1000, s.ci_high_per_1000,
                        now_iso, now_iso,
                    ),
                )
            else:
                conn.execute(
                    """
                    UPDATE incident_investigations
                    SET severity = ?, unique_cases = ?, eligible_exposure = ?,
                        observed_rate_per_1000 = ?, baseline_rate_per_1000 = ?,
                        ci_low = ?, ci_high = ?, updated_at_utc = ?
                    WHERE incident_id = ?
                    """,
                    (
                        s.severity, s.unique_cases, s.eligible_exposure,
                        s.observed_rate_per_1000, s.baseline_rate_per_1000,
                        s.ci_low_per_1000, s.ci_high_per_1000, now_iso, inc_id,
                    ),
                )
        conn.commit()
        sig_map = {f"INC-{s.entity_type.upper()}-{s.entity_id}": s for s in signals}
        rows = conn.execute(
            "SELECT * FROM incident_investigations ORDER BY CASE severity WHEN 'HIGH' THEN 0 ELSE 1 END, observed_rate_per_1000 DESC"
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            sig = sig_map.get(d["incident_id"])
            d["affected_case_ids"] = sig.affected_case_ids if sig else []
            d["rate_ratio"] = sig.rate_ratio if sig else 0.0
            d["rate_difference_per_1000"] = sig.rate_difference_per_1000 if sig else 0.0
            d["volume_status"] = sig.volume_status if sig else "SUFFICIENT"
            d["baseline_definition"] = sig.baseline_definition if sig else ""
            d["rationale"] = sig.rationale if sig else ""
            out.append(d)
        return out


def assign_incident_owner(
    conn: sqlite3.Connection, incident_id: str, owner_id: str, owner_role: str
) -> dict:
    now_iso = datetime.now(timezone.utc).isoformat()
    row = conn.execute(
        "SELECT * FROM incident_investigations WHERE incident_id = ?", (incident_id,)
    ).fetchone()
    if not row:
        raise ValueError(f"Incident {incident_id} not found")
    new_status = "INVESTIGATING" if row["status"] == "OPEN" else row["status"]
    conn.execute(
        """
        UPDATE incident_investigations
        SET owner_id = ?, owner_role = ?, status = ?, updated_at_utc = ?
        WHERE incident_id = ?
        """,
        (owner_id, owner_role, new_status, now_iso, incident_id),
    )
    conn.commit()
    return dict(conn.execute("SELECT * FROM incident_investigations WHERE incident_id = ?", (incident_id,)).fetchone())


def add_incident_note(
    conn: sqlite3.Connection, incident_id: str, hypothesis: Optional[str], evidence_notes: str
) -> dict:
    now_iso = datetime.now(timezone.utc).isoformat()
    row = conn.execute(
        "SELECT * FROM incident_investigations WHERE incident_id = ?", (incident_id,)
    ).fetchone()
    if not row:
        raise ValueError(f"Incident {incident_id} not found")
    prev_notes = row["evidence_notes"] or ""
    combined = f"{prev_notes}\n[{now_iso}] {evidence_notes}".strip() if prev_notes else f"[{now_iso}] {evidence_notes}"
    conn.execute(
        """
        UPDATE incident_investigations
        SET hypothesis = COALESCE(?, hypothesis),
            evidence_notes = ?,
            status = CASE WHEN status = 'OPEN' THEN 'INVESTIGATING' ELSE status END,
            updated_at_utc = ?
        WHERE incident_id = ?
        """,
        (hypothesis, combined, now_iso, incident_id),
    )
    conn.commit()
    return dict(conn.execute("SELECT * FROM incident_investigations WHERE incident_id = ?", (incident_id,)).fetchone())


def record_incident_disposition(
    conn: sqlite3.Connection,
    incident_id: str,
    disposition: str,
    evidence_notes: str,
    actor_id: str,
) -> dict:
    if disposition not in VALID_DISPOSITIONS:
        raise ValueError(f"Invalid disposition '{disposition}'. Allowed: {sorted(VALID_DISPOSITIONS)}")
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    cooldown = (now + timedelta(hours=24)).isoformat()
    row = conn.execute(
        "SELECT * FROM incident_investigations WHERE incident_id = ?", (incident_id,)
    ).fetchone()
    if not row:
        raise ValueError(f"Incident {incident_id} not found")
    prev_notes = row["evidence_notes"] or ""
    combined = f"{prev_notes}\n[DISPOSITION {disposition} @ {now_iso} by {actor_id}] {evidence_notes}".strip()
    new_status = "CLOSED" if disposition in {"NOT_SUBSTANTIATED", "CLOSED_WITH_MONITORING"} else "DISPOSITION_RECORDED"
    conn.execute(
        """
        UPDATE incident_investigations
        SET disposition = ?, disposition_by = ?, disposition_at_utc = ?,
            evidence_notes = ?, status = ?, cooldown_until_utc = ?, updated_at_utc = ?
        WHERE incident_id = ?
        """,
        (disposition, actor_id, now_iso, combined, new_status, cooldown, now_iso, incident_id),
    )
    conn.commit()
    return dict(conn.execute("SELECT * FROM incident_investigations WHERE incident_id = ?", (incident_id,)).fetchone())


def create_capa(
    conn: sqlite3.Connection,
    entity_type: str,
    entity_id: str,
    containment_action: str,
    corrective_action: str,
    owner_role: str,
    owner_id: str,
) -> dict:
    now_iso = datetime.now(timezone.utc).isoformat()
    cur = conn.execute(
        """
        INSERT INTO capa_actions (
            entity_type, entity_id, containment_action, corrective_action,
            status, owner_role, owner_id, created_at, updated_at
        ) VALUES (?, ?, ?, ?, 'OPEN', ?, ?, ?, ?)
        """,
        (entity_type, entity_id, containment_action, corrective_action, owner_role, owner_id, now_iso, now_iso),
    )
    conn.commit()
    return dict(
        conn.execute("SELECT * FROM capa_actions WHERE capa_id = ?", (cur.lastrowid,)).fetchone()
    )
