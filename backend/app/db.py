"""SQLite data plane and idempotent synthetic benchmark seeder for ResolveIQ."""

import csv
import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from .models import InteractionIngestRequest

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "resolveiq.db"
DEFAULT_SYNTHETIC_DIR = (
    Path(__file__).resolve().parent.parent.parent / "data" / "synthetic"
)


class ThreadSafeSQLiteConnection:
    """Per-thread SQLite connection pool wrapper to eliminate concurrent FastAPI threadpool cursor races."""

    def __init__(self, db_path: Path | str):
        self._db_path = str(db_path)
        self._local = threading.local()
        self._lock = threading.Lock()
        self._conns: list[sqlite3.Connection] = []
        # Initialize primary connection and enable WAL mode once for file-backed DBs
        primary = self._get_conn()
        if self._db_path != ":memory:":
            primary.execute("PRAGMA journal_mode = WAL;")

    def _get_conn(self) -> sqlite3.Connection:
        conn = getattr(self._local, "conn", None)
        if conn is None:
            conn = sqlite3.connect(
                self._db_path, check_same_thread=False, timeout=15.0, isolation_level=None
            )
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON;")
            conn.execute("PRAGMA busy_timeout = 5000;")
            self._local.conn = conn
            with self._lock:
                self._conns.append(conn)
        return conn

    def execute(self, sql: str, parameters: Any = ()):
        return self._get_conn().execute(sql, parameters)

    def executemany(self, sql: str, seq_of_parameters: Any):
        return self._get_conn().executemany(sql, seq_of_parameters)

    def executescript(self, sql_script: str):
        return self._get_conn().executescript(sql_script)

    def commit(self) -> None:
        conn = self._get_conn()
        if conn.in_transaction:
            conn.commit()

    def rollback(self) -> None:
        conn = self._get_conn()
        if conn.in_transaction:
            conn.rollback()

    def close(self) -> None:
        with self._lock:
            for c in self._conns:
                try:
                    c.close()
                except Exception:
                    pass
            self._conns.clear()
        self._local = threading.local()

    def __getattr__(self, name: str) -> Any:
        return getattr(self._get_conn(), name)


def get_connection(db_path: Path = DEFAULT_DB_PATH) -> sqlite3.Connection:
    return ThreadSafeSQLiteConnection(db_path)  # type: ignore[return-value]


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS customers (
            customer_id TEXT PRIMARY KEY,
            display_name TEXT,
            phone_masked TEXT,
            email TEXT,
            city TEXT,
            area TEXT,
            default_route_id TEXT,
            preferred_language TEXT,
            customer_segment TEXT,
            synthetic_record INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS products (
            product_id TEXT PRIMARY KEY,
            product_name TEXT,
            handling_class TEXT,
            synthetic_record INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS batches (
            batch_id TEXT PRIMARY KEY,
            product_id TEXT,
            city TEXT,
            production_date TEXT,
            qa_status TEXT,
            synthetic_record INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS routes (
            route_id TEXT PRIMARY KEY,
            city TEXT,
            service_zone TEXT,
            synthetic_record INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS riders (
            rider_id TEXT PRIMARY KEY,
            city TEXT,
            display_name TEXT,
            synthetic_record INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS orders (
            order_id TEXT PRIMARY KEY,
            customer_id TEXT,
            city TEXT,
            sales_channel TEXT,
            order_created_at_ist TEXT,
            scheduled_delivery_date TEXT,
            order_status TEXT,
            invoice_ref TEXT,
            currency TEXT,
            synthetic_record INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS order_items (
            order_item_id TEXT PRIMARY KEY,
            order_id TEXT,
            product_id TEXT,
            quantity_ordered INTEGER,
            batch_id TEXT,
            unit_price_inr REAL,
            synthetic_record INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS deliveries (
            delivery_id TEXT PRIMARY KEY,
            order_id TEXT,
            city TEXT,
            route_id TEXT,
            rider_id TEXT,
            delivery_status TEXT,
            promised_window_start_ist TEXT,
            promised_window_end_ist TEXT,
            pod_timestamp_ist TEXT,
            proof_of_delivery_ref TEXT,
            synthetic_record INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS attachments_manifest (
            attachment_id TEXT PRIMARY KEY,
            ticket_id TEXT,
            file_name TEXT,
            media_type TEXT,
            evidence_kind TEXT,
            synthetic_visual_asset_included INTEGER DEFAULT 0,
            placeholder_uri TEXT,
            description TEXT,
            vision_ground_truth TEXT,
            is_synthetic INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS cases (
            case_id TEXT PRIMARY KEY,
            customer_id TEXT,
            status TEXT DEFAULT 'OPEN',
            channel TEXT,
            city TEXT,
            created_at_ist TEXT,
            updated_at_ist TEXT,
            synthetic_record INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS interactions (
            ticket_id TEXT PRIMARY KEY,
            case_id TEXT NOT NULL,
            parent_ticket_id TEXT,
            contact_sequence INTEGER DEFAULT 1,
            is_repeat_contact INTEGER DEFAULT 0,
            customer_provided_order_ref TEXT,
            invoice_ref TEXT,
            channel TEXT,
            city TEXT,
            complaint_text TEXT NOT NULL,
            created_at_ist TEXT NOT NULL,
            reported_delivery_date TEXT,
            has_attachment INTEGER DEFAULT 0,
            attachment_id TEXT,
            reported_units_missing INTEGER DEFAULT 0,
            reported_refund_amount_inr REAL DEFAULT 0,
            source_system TEXT,
            synthetic_record INTEGER DEFAULT 1,
            FOREIGN KEY (case_id) REFERENCES cases(case_id)
        );

        CREATE TABLE IF NOT EXISTS mock_context_responses (
            ticket_id TEXT PRIMARY KEY,
            customer_id TEXT,
            matched_order_id TEXT,
            match_method TEXT,
            match_confidence REAL,
            order_status TEXT,
            order_city TEXT,
            product_id TEXT,
            batch_id TEXT,
            quantity_ordered INTEGER,
            delivery_id TEXT,
            delivery_status TEXT,
            route_id TEXT,
            rider_id TEXT,
            pod_timestamp_ist TEXT,
            source_timestamp_ist TEXT,
            source_system TEXT
        );

        CREATE TABLE IF NOT EXISTS policy_rules (
            rule_id TEXT PRIMARY KEY,
            category TEXT NOT NULL,
            condition TEXT NOT NULL,
            demo_action TEXT NOT NULL,
            auto_execution TEXT NOT NULL,
            human_owner TEXT NOT NULL,
            source_status TEXT NOT NULL,
            effective_from TEXT DEFAULT '2026-01-01',
            effective_to TEXT,
            version TEXT DEFAULT 'demo-v1'
        );

        CREATE TABLE IF NOT EXISTS audit_events (
            event_id INTEGER PRIMARY KEY AUTOINCREMENT,
            entity_type TEXT NOT NULL,
            entity_id TEXT NOT NULL,
            action TEXT NOT NULL,
            actor_role TEXT NOT NULL,
            actor_id TEXT NOT NULL,
            details_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS understanding_outputs (
            ticket_id TEXT PRIMARY KEY,
            case_id TEXT NOT NULL,
            language_code TEXT NOT NULL,
            english_translation TEXT,
            category TEXT NOT NULL,
            urgency TEXT NOT NULL,
            food_safety_cue INTEGER NOT NULL DEFAULT 0,
            natural_variation_cue INTEGER NOT NULL DEFAULT 0,
            extracted_order_ref TEXT,
            extracted_batch_ref TEXT,
            image_observation TEXT,
            confidence REAL NOT NULL,
            model_provider TEXT NOT NULL,
            model_version TEXT NOT NULL,
            prompt_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS context_snapshots (
            ticket_id TEXT PRIMARY KEY,
            case_id TEXT NOT NULL,
            match_status TEXT NOT NULL,
            match_method TEXT NOT NULL,
            match_confidence REAL NOT NULL,
            abstention_reason TEXT,
            channel TEXT NOT NULL,
            channel_ownership TEXT NOT NULL,
            customer_id TEXT,
            order_id TEXT,
            order_date TEXT,
            order_status TEXT,
            city TEXT,
            product_id TEXT,
            product_name TEXT,
            batch_id TEXT,
            batch_qa_status TEXT,
            quantity_ordered INTEGER,
            delivery_id TEXT,
            delivery_status TEXT,
            route_id TEXT,
            rider_id TEXT,
            pod_timestamp_ist TEXT,
            promised_window_end_ist TEXT,
            source_system TEXT NOT NULL,
            retrieved_at_utc TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS policy_recommendations (
            case_id TEXT PRIMARY KEY,
            ticket_id TEXT NOT NULL,
            recommendation TEXT NOT NULL,
            reason_codes_json TEXT NOT NULL,
            policy_id TEXT NOT NULL,
            policy_version TEXT NOT NULL,
            source_status TEXT NOT NULL,
            supporting_evidence_json TEXT NOT NULL,
            missing_information_json TEXT NOT NULL,
            required_approver TEXT NOT NULL,
            autonomy_level TEXT NOT NULL,
            human_review_required INTEGER NOT NULL DEFAULT 1,
            decision_confidence REAL NOT NULL,
            limitations_json TEXT NOT NULL,
            draft_reply TEXT NOT NULL,
            draft_language TEXT NOT NULL,
            explainability_summary TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS policy_decisions (
            decision_id INTEGER PRIMARY KEY AUTOINCREMENT,
            case_id TEXT NOT NULL,
            ticket_id TEXT NOT NULL,
            action TEXT NOT NULL,
            previous_status TEXT NOT NULL,
            new_status TEXT NOT NULL,
            policy_id TEXT NOT NULL,
            policy_version TEXT NOT NULL,
            actor_role TEXT NOT NULL,
            actor_id TEXT NOT NULL,
            rationale TEXT,
            final_reply_text TEXT,
            escalation_target TEXT,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS customer_communications (
            comm_id INTEGER PRIMARY KEY AUTOINCREMENT,
            case_id TEXT NOT NULL,
            direction TEXT NOT NULL,
            message_text TEXT NOT NULL,
            language_code TEXT,
            send_status TEXT NOT NULL,
            approved_by_role TEXT,
            approved_by_id TEXT,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS investigations (
            investigation_id INTEGER PRIMARY KEY AUTOINCREMENT,
            case_id TEXT NOT NULL,
            queue_type TEXT NOT NULL,
            owner_role TEXT NOT NULL,
            owner_id TEXT,
            status TEXT NOT NULL DEFAULT 'OPEN',
            notes TEXT,
            batch_id TEXT,
            route_id TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS entity_exposure (
            entity_type TEXT NOT NULL,
            entity_id TEXT NOT NULL,
            city TEXT,
            window_start TEXT,
            window_end TEXT,
            eligible_exposure INTEGER NOT NULL,
            baseline_rate_per_1000 REAL NOT NULL,
            PRIMARY KEY (entity_type, entity_id)
        );

        CREATE TABLE IF NOT EXISTS capa_actions (
            capa_id INTEGER PRIMARY KEY AUTOINCREMENT,
            entity_type TEXT NOT NULL,
            entity_id TEXT NOT NULL,
            containment_action TEXT NOT NULL,
            corrective_action TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'OPEN',
            owner_role TEXT NOT NULL,
            owner_id TEXT NOT NULL,
            effectiveness_notes TEXT,
            verified_by TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        """
    )
    conn.commit()
    from .migrations import run_migrations
    run_migrations(conn)


def _bool_int(val: Any) -> int:
    return 1 if str(val).strip().lower() in {"true", "1", "yes"} else 0


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def save_understanding(
    conn: sqlite3.Connection, case_id: str, u: Any
) -> None:
    details = u.model_dump() if hasattr(u, "model_dump") else {}
    conn.execute(
        """
        INSERT OR REPLACE INTO understanding_outputs (
            ticket_id, case_id, language_code, english_translation, category, urgency,
            food_safety_cue, natural_variation_cue, extracted_order_ref, extracted_batch_ref,
            image_observation, confidence, model_provider, model_version, prompt_hash,
            created_at, details_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            u.ticket_id,
            case_id,
            u.language_code,
            u.english_translation,
            u.category,
            u.urgency,
            1 if u.food_safety_cue else 0,
            1 if u.natural_variation_cue else 0,
            u.extracted_order_ref,
            u.extracted_batch_ref,
            u.image_observation,
            u.confidence,
            u.model_provider,
            u.model_version,
            u.prompt_hash,
            datetime.now(timezone.utc).isoformat(),
            json.dumps(details, ensure_ascii=False),
        ),
    )


def save_context_snapshot(conn: sqlite3.Connection, ctx: Any) -> None:
    conn.execute(
        """
        INSERT OR REPLACE INTO context_snapshots (
            ticket_id, case_id, match_status, match_method, match_confidence, abstention_reason,
            channel, channel_ownership, customer_id, order_id, order_date, order_status, city,
            product_id, product_name, batch_id, batch_qa_status, quantity_ordered,
            delivery_id, delivery_status, route_id, rider_id, pod_timestamp_ist,
            promised_window_end_ist, source_system, retrieved_at_utc
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            ctx.ticket_id,
            ctx.case_id,
            ctx.match_status,
            ctx.match_method,
            ctx.match_confidence,
            ctx.abstention_reason,
            ctx.channel,
            ctx.channel_ownership,
            ctx.customer_id,
            ctx.order_id,
            ctx.order_date,
            ctx.order_status,
            ctx.city,
            ctx.product_id,
            ctx.product_name,
            ctx.batch_id,
            ctx.batch_qa_status,
            ctx.quantity_ordered,
            ctx.delivery_id,
            ctx.delivery_status,
            ctx.route_id,
            ctx.rider_id,
            ctx.pod_timestamp_ist,
            ctx.promised_window_end_ist,
            ctx.source_system,
            ctx.retrieved_at_utc,
        ),
    )


def save_recommendation(conn: sqlite3.Connection, bundle: Any) -> None:
    p = bundle.policy
    checks_serialized = json.dumps(
        [c.model_dump() if hasattr(c, "model_dump") else c for c in getattr(p, "checks", [])],
        ensure_ascii=False,
    )
    conn.execute(
        """
        INSERT OR REPLACE INTO policy_recommendations (
            case_id, ticket_id, recommendation, reason_codes_json, policy_id, policy_version,
            source_status, supporting_evidence_json, missing_information_json, required_approver,
            autonomy_level, human_review_required, decision_confidence, limitations_json,
            draft_reply, draft_language, explainability_summary, created_at, checks_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            bundle.case_id,
            bundle.ticket_id,
            p.recommendation,
            json.dumps(p.reason_codes),
            p.policy_id,
            p.policy_version,
            p.source_status,
            json.dumps(p.supporting_evidence_refs),
            json.dumps(p.missing_information),
            p.required_approver,
            p.autonomy_level,
            1 if p.human_review_required else 0,
            p.decision_confidence,
            json.dumps(p.limitations),
            bundle.draft_reply,
            bundle.draft_language,
            bundle.explainability_summary,
            datetime.now(timezone.utc).isoformat(),
            checks_serialized,
        ),
    )


def record_audit_event(
    conn: sqlite3.Connection,
    entity_type: str,
    entity_id: str,
    action: str,
    actor_role: str,
    actor_id: str,
    details: dict[str, Any],
) -> None:
    conn.execute(
        """
        INSERT INTO audit_events (entity_type, entity_id, action, actor_role, actor_id, details_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            entity_type,
            entity_id,
            action,
            actor_role,
            actor_id,
            json.dumps(details, ensure_ascii=False),
            datetime.now(timezone.utc).isoformat(),
        ),
    )


def ingest_interaction(
    conn: sqlite3.Connection,
    req: InteractionIngestRequest,
    actor_role: str = "system",
    actor_id: str = "ingestion-adapter",
) -> tuple[str, bool]:
    """Idempotently ingest a ticket interaction and link repeat contacts to their case."""
    existing = conn.execute(
        "SELECT ticket_id, case_id FROM interactions WHERE ticket_id = ?",
        (req.ticket_id,),
    ).fetchone()
    if existing:
        return existing["case_id"], False

    case_id = req.case_id or f"CASE-{req.ticket_id}"
    customer_id = req.customer_id
    if not customer_id and req.customer_provided_order_ref:
        order_row = conn.execute(
            "SELECT customer_id FROM orders WHERE order_id = ?",
            (req.customer_provided_order_ref,),
        ).fetchone()
        if order_row:
            customer_id = order_row["customer_id"]

    existing_case = conn.execute(
        "SELECT case_id, customer_id FROM cases WHERE case_id = ?",
        (case_id,),
    ).fetchone()
    if not existing_case:
        conn.execute(
            """
            INSERT INTO cases (case_id, customer_id, status, channel, city, created_at_ist, updated_at_ist, synthetic_record)
            VALUES (?, ?, 'OPEN', ?, ?, ?, ?, ?)
            """,
            (
                case_id,
                customer_id,
                req.channel,
                req.city,
                req.created_at_ist,
                req.created_at_ist,
                1 if req.synthetic_record else 0,
            ),
        )
    else:
        conn.execute(
            """
            UPDATE cases
            SET updated_at_ist = MAX(updated_at_ist, ?),
                customer_id = COALESCE(customer_id, ?)
            WHERE case_id = ?
            """,
            (req.created_at_ist, customer_id, case_id),
        )

    conn.execute(
        """
        INSERT INTO interactions (
            ticket_id, case_id, parent_ticket_id, contact_sequence, is_repeat_contact,
            customer_provided_order_ref, invoice_ref, channel, city, complaint_text,
            created_at_ist, reported_delivery_date, has_attachment, attachment_id,
            reported_units_missing, reported_refund_amount_inr, source_system, synthetic_record
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            req.ticket_id,
            case_id,
            req.parent_ticket_id or None,
            req.contact_sequence,
            1 if req.is_repeat_contact else 0,
            req.customer_provided_order_ref or None,
            req.invoice_ref or None,
            req.channel,
            req.city,
            req.complaint_text,
            req.created_at_ist,
            req.reported_delivery_date or None,
            1 if req.has_attachment else 0,
            req.attachment_id or None,
            req.reported_units_missing,
            req.reported_refund_amount_inr,
            req.source_system,
            1 if req.synthetic_record else 0,
        ),
    )

    record_audit_event(
        conn,
        entity_type="interaction",
        entity_id=req.ticket_id,
        action="INGESTED",
        actor_role=actor_role,
        actor_id=actor_id,
        details={
            "case_id": case_id,
            "is_repeat_contact": req.is_repeat_contact,
            "channel": req.channel,
            "source_system": req.source_system,
        },
    )
    conn.commit()
    return case_id, True


def seed_synthetic_data(
    conn: sqlite3.Connection, synthetic_dir: Path = DEFAULT_SYNTHETIC_DIR
) -> dict[str, int]:
    """Load synthetic benchmark reference tables, policy rules, and 400 interactions idempotently."""
    init_schema(conn)

    # Load reference tables with INSERT OR IGNORE for idempotency
    for row in _read_csv(synthetic_dir / "customers.csv"):
        city = row["city"]
        area_default = f"{city} · Zone 01"
        conn.execute(
            """INSERT OR IGNORE INTO customers
            (customer_id, display_name, phone_masked, email, city, area, default_route_id, preferred_language, customer_segment, synthetic_record)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                row["customer_id"],
                row["display_name"],
                row["phone_masked"],
                row["email"],
                city,
                area_default,
                None,
                row["preferred_language"],
                row["customer_segment"],
                _bool_int(row["synthetic_record"]),
            ),
        )

    for row in _read_csv(synthetic_dir / "products.csv"):
        conn.execute(
            """INSERT OR IGNORE INTO products (product_id, product_name, handling_class, synthetic_record)
            VALUES (?, ?, ?, ?)""",
            (
                row["product_id"],
                row["product_name"],
                row["handling_class"],
                _bool_int(row["synthetic_record"]),
            ),
        )

    for row in _read_csv(synthetic_dir / "batches.csv"):
        conn.execute(
            """INSERT OR IGNORE INTO batches (batch_id, product_id, city, production_date, qa_status, synthetic_record)
            VALUES (?, ?, ?, ?, ?, ?)""",
            (
                row["batch_id"],
                row["product_id"],
                row["city"],
                row["production_date"],
                row["qa_status"],
                _bool_int(row["synthetic_record"]),
            ),
        )

    for row in _read_csv(synthetic_dir / "routes.csv"):
        conn.execute(
            """INSERT OR IGNORE INTO routes (route_id, city, service_zone, synthetic_record)
            VALUES (?, ?, ?, ?)""",
            (
                row["route_id"],
                row["city"],
                row["service_zone"],
                _bool_int(row["synthetic_record"]),
            ),
        )

    for row in _read_csv(synthetic_dir / "riders.csv"):
        conn.execute(
            """INSERT OR IGNORE INTO riders (rider_id, city, display_name, synthetic_record)
            VALUES (?, ?, ?, ?)""",
            (
                row["rider_id"],
                row["city"],
                row["display_name"],
                _bool_int(row["synthetic_record"]),
            ),
        )

    for row in _read_csv(synthetic_dir / "orders.csv"):
        conn.execute(
            """INSERT OR IGNORE INTO orders
            (order_id, customer_id, city, sales_channel, order_created_at_ist, scheduled_delivery_date, order_status, invoice_ref, currency, synthetic_record)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                row["order_id"],
                row["customer_id"],
                row["city"],
                row["sales_channel"],
                row["order_created_at_ist"],
                row["scheduled_delivery_date"],
                row["order_status"],
                row["invoice_ref"],
                row["currency"],
                _bool_int(row["synthetic_record"]),
            ),
        )

    for row in _read_csv(synthetic_dir / "order_items.csv"):
        conn.execute(
            """INSERT OR IGNORE INTO order_items
            (order_item_id, order_id, product_id, quantity_ordered, batch_id, unit_price_inr, synthetic_record)
            VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                row["order_item_id"],
                row["order_id"],
                row["product_id"],
                int(row["quantity_ordered"]),
                row["batch_id"],
                float(row["unit_price_inr"]),
                _bool_int(row["synthetic_record"]),
            ),
        )

    for row in _read_csv(synthetic_dir / "deliveries.csv"):
        conn.execute(
            """INSERT OR IGNORE INTO deliveries
            (delivery_id, order_id, city, route_id, rider_id, delivery_status, promised_window_start_ist, promised_window_end_ist, pod_timestamp_ist, proof_of_delivery_ref, synthetic_record)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                row["delivery_id"],
                row["order_id"],
                row["city"],
                row["route_id"],
                row["rider_id"],
                row["delivery_status"],
                row["promised_window_start_ist"],
                row["promised_window_end_ist"],
                row["pod_timestamp_ist"],
                row["proof_of_delivery_ref"],
                _bool_int(row["synthetic_record"]),
            ),
        )

    for row in _read_csv(synthetic_dir / "attachments_manifest.csv"):
        conn.execute(
            """INSERT OR IGNORE INTO attachments_manifest
            (attachment_id, ticket_id, file_name, media_type, evidence_kind, synthetic_visual_asset_included, placeholder_uri, description, vision_ground_truth, is_synthetic)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                row["attachment_id"],
                row["ticket_id"],
                row["file_name"],
                row["media_type"],
                row["evidence_kind"],
                _bool_int(row["synthetic_visual_asset_included"]),
                row["placeholder_uri"],
                row["description"],
                row["vision_ground_truth"],
                _bool_int(row["is_synthetic"]),
            ),
        )

    for row in _read_csv(synthetic_dir / "demo_context_lookup_responses.csv"):
        conn.execute(
            """INSERT OR IGNORE INTO mock_context_responses
            (ticket_id, customer_id, matched_order_id, match_method, match_confidence, order_status, order_city, product_id, batch_id, quantity_ordered, delivery_id, delivery_status, route_id, rider_id, pod_timestamp_ist, source_timestamp_ist, source_system)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                row["ticket_id"],
                row["customer_id"] or None,
                row["matched_order_id"] or None,
                row["match_method"],
                float(row["match_confidence"]) if row["match_confidence"] else None,
                row["order_status"] or None,
                row["order_city"] or None,
                row["product_id"] or None,
                row["batch_id"] or None,
                int(row["quantity_ordered"]) if row["quantity_ordered"] else None,
                row["delivery_id"] or None,
                row["delivery_status"] or None,
                row["route_id"] or None,
                row["rider_id"] or None,
                row["pod_timestamp_ist"] or None,
                row["source_timestamp_ist"] or None,
                row["source_system"],
            ),
        )

    for row in _read_csv(synthetic_dir / "configuration" / "demo_policy_rules.csv"):
        conn.execute(
            """INSERT OR IGNORE INTO policy_rules
            (rule_id, category, condition, demo_action, auto_execution, human_owner, source_status, effective_from, version)
            VALUES (?, ?, ?, ?, ?, ?, ?, '2026-01-01', 'demo-v1')""",
            (
                row["rule_id"],
                row["category"],
                row["condition"],
                row["demo_action"],
                row["auto_execution"],
                row["human_owner"],
                row["source_status"],
            ),
        )

    exposure_path = synthetic_dir / "evaluation" / "entity_exposure_metrics.csv"
    if exposure_path.exists():
        # Load only denominators & baselines; never load is_planted_signal or observed_rate
        for row in _read_csv(exposure_path):
            conn.execute(
                """INSERT OR IGNORE INTO entity_exposure
                (entity_type, entity_id, city, window_start, window_end, eligible_exposure, baseline_rate_per_1000)
                VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    row["entity_type"],
                    row["entity_id"],
                    row["city"],
                    row["window_start"],
                    row["window_end"],
                    int(row["eligible_exposure"]),
                    float(row["baseline_rate_per_1000"]),
                ),
            )

    # Map customer_id from mock_context_responses only to populate customer ownership on cases
    # (never leaked into classifier_payload).
    context_cust_map = {
        r["ticket_id"]: r["customer_id"]
        for r in conn.execute(
            "SELECT ticket_id, customer_id FROM mock_context_responses WHERE customer_id IS NOT NULL"
        ).fetchall()
    }

    inserted_interactions = 0
    for row in _read_csv(synthetic_dir / "inference_input.csv"):
        req = InteractionIngestRequest(
            ticket_id=row["ticket_id"],
            case_id=row["case_id"],
            parent_ticket_id=row["parent_ticket_id"] or None,
            contact_sequence=int(row["contact_sequence"]),
            is_repeat_contact=_bool_int(row["is_repeat_contact"]) == 1,
            customer_provided_order_ref=row["customer_provided_order_ref"] or None,
            invoice_ref=row["invoice_ref"] or None,
            channel=row["channel"],
            city=row["city"] or None,
            complaint_text=row["complaint_text"],
            created_at_ist=row["created_at_ist"],
            reported_delivery_date=row["reported_delivery_date"] or None,
            has_attachment=_bool_int(row["has_attachment"]) == 1,
            attachment_id=row["attachment_id"] or None,
            reported_units_missing=int(row["reported_units_missing"] or 0),
            reported_refund_amount_inr=float(row["reported_refund_amount_inr"] or 0.0),
            source_system=row["source_system"],
            synthetic_record=_bool_int(row["synthetic_record"]) == 1,
            customer_id=context_cust_map.get(row["ticket_id"]),
        )
        _, created = ingest_interaction(conn, req, actor_role="system", actor_id="synthetic-seeder")
        if created:
            inserted_interactions += 1

    # Seed 5 dedicated scenario personas + area backfills for CRM pattern demos
    _seed_demo_scenarios(conn)

    conn.commit()
    return {
        "cases": conn.execute("SELECT COUNT(*) FROM cases").fetchone()[0],
        "interactions": conn.execute("SELECT COUNT(*) FROM interactions").fetchone()[0],
        "repeat_contacts": conn.execute(
            "SELECT COUNT(*) FROM interactions WHERE is_repeat_contact = 1"
        ).fetchone()[0],
        "policy_rules": conn.execute("SELECT COUNT(*) FROM policy_rules").fetchone()[0],
        "newly_inserted_interactions": inserted_interactions,
    }


def _seed_demo_scenarios(conn: sqlite3.Connection) -> None:
    """Seed named demo accounts illustrating Area Issue, Policy Misuse, Batch Spike, Tamper Risk, and Clean Account."""
    personas = [
        ("CUST-DEMO-AREA", "Ananya Reddy (Area Issue Demo)", "+91-98490-00101", "ananya@demo.invalid", "Hyderabad", "Madhapur", "RTE-HYD-PLANTED", "te-en", "subscriber"),
        ("CUST-DEMO-MISUSE", "Vikram Rao (Policy Misuse Demo)", "+91-98490-00102", "vikram@demo.invalid", "Hyderabad", "Jubilee Hills", "RTE-HYD-02", "en", "subscriber"),
        ("CUST-DEMO-BATCH", "Lakshmi Devi (Batch QA Demo)", "+91-98490-00103", "lakshmi@demo.invalid", "Hyderabad", "Kondapur", "RTE-HYD-05", "te", "subscriber"),
        ("CUST-DEMO-TAMPER", "Rohan Sharma (Tamper Risk Demo)", "+91-98490-00104", "rohan@demo.invalid", "Bengaluru", "Indiranagar", "RTE-BEN-03", "hi-Latn", "subscriber"),
        ("CUST-DEMO-CLEAN", "Meera Nair (Clean Autonomous Demo)", "+91-98490-00105", "meera@demo.invalid", "Bengaluru", "Koramangala", "RTE-BEN-01", "en", "subscriber"),
    ]
    for p in personas:
        conn.execute(
            """INSERT OR IGNORE INTO customers
            (customer_id, display_name, phone_masked, email, city, area, default_route_id, preferred_language, customer_segment, synthetic_record)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
            p,
        )

    demo_orders = [
        ("ORD-DEMO-AREA-1", "CUST-DEMO-AREA", "Hyderabad", "sid_app", "2026-12-08T21:00:00+05:30", "2026-12-09", "FULFILLED", "INV-D-101", "MILK_COW_1L", 2, "BAT-0008", "RTE-HYD-PLANTED", "RDR-HYD-03", "DELIVERED"),
        ("ORD-DEMO-AREA-2", "CUST-DEMO-AREA", "Hyderabad", "sid_app", "2026-12-10T21:00:00+05:30", "2026-12-11", "FULFILLED", "INV-D-102", "MILK_BUFFALO_1L", 1, "BAT-0008", "RTE-HYD-PLANTED", "RDR-HYD-03", "NOT_DELIVERED"),
        ("ORD-DEMO-MISUSE-1", "CUST-DEMO-MISUSE", "Hyderabad", "sid_app", "2026-12-11T21:10:00+05:30", "2026-12-12", "FULFILLED", "INV-D-201", "MILK_COW_1L", 2, "BAT-0048", "RTE-HYD-02", "RDR-HYD-05", "DELIVERED"),
        ("ORD-DEMO-BATCH-1", "CUST-DEMO-BATCH", "Hyderabad", "sid_app", "2026-12-05T20:30:00+05:30", "2026-12-06", "FULFILLED", "INV-D-301", "MILK_COW_1L", 2, "BAT-PLANTED-001", "RTE-HYD-05", "RDR-HYD-11", "DELIVERED"),
        ("ORD-DEMO-TAMPER-1", "CUST-DEMO-TAMPER", "Bengaluru", "sid_app", "2026-12-11T21:00:00+05:30", "2026-12-12", "FULFILLED", "INV-D-401", "PANEER_200G", 2, "BAT-0055", "RTE-BEN-03", "RDR-BEN-04", "DELIVERED"),
        ("ORD-DEMO-CLEAN-1", "CUST-DEMO-CLEAN", "Bengaluru", "sid_app", "2026-12-11T21:00:00+05:30", "2026-12-12", "FULFILLED", "INV-D-501", "MILK_A2_1L", 1, "BAT-0003", "RTE-BEN-01", "RDR-BEN-01", "DELIVERED"),
        ("ORD-DEMO-CLEAN-2", "CUST-DEMO-CLEAN", "Bengaluru", "sid_app", "2026-12-18T21:15:00+05:30", "2026-12-19", "FULFILLED", "INV-D-502", "MILK_A2_1L", 2, "BAT-0003", "RTE-BEN-01", "RDR-BEN-01", "NOT_DELIVERED"),
    ]
    price_map = {
        "MILK_A2_1L": 95.0,
        "MILK_BUFFALO_1L": 84.0,
        "MILK_COW_1L": 72.0,
        "PANEER_200G": 110.0,
    }
    for oid, cid, city, ch, c_at, s_dt, o_st, inv, pid, qty, bid, rid, rdr, d_st in demo_orders:
        conn.execute(
            """INSERT OR IGNORE INTO orders
            (order_id, customer_id, city, sales_channel, order_created_at_ist, scheduled_delivery_date, order_status, invoice_ref, currency, synthetic_record)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'INR', 1)""",
            (oid, cid, city, ch, c_at, s_dt, o_st, inv),
        )
        conn.execute(
            """INSERT OR IGNORE INTO order_items
            (order_item_id, order_id, product_id, quantity_ordered, batch_id, unit_price_inr, synthetic_record)
            VALUES (?, ?, ?, ?, ?, ?, 1)""",
            (f"OI-{oid}", oid, pid, qty, bid, price_map.get(pid, 72.0)),
        )
        conn.execute(
            """INSERT OR IGNORE INTO deliveries
            (delivery_id, order_id, city, route_id, rider_id, delivery_status, promised_window_start_ist, promised_window_end_ist, pod_timestamp_ist, proof_of_delivery_ref, synthetic_record)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
            (f"DLV-{oid}", oid, city, rid, rdr, d_st, f"{s_dt}T05:00:00+05:30", f"{s_dt}T07:30:00+05:30", f"{s_dt}T06:45:00+05:30", f"POD-{oid}"),
        )

    # Seed peer missing-delivery cases in Madhapur (RTE-HYD-PLANTED) so Area Pattern triggers
    peer_area_cases = [
        ("CUST-PEER-MAD-1", "Madhapur", "RTE-HYD-PLANTED", "CASE-PEER-MAD-1", "TKT-PEER-MAD-1", "Morning milk missed in Madhapur today", "MISSED_DELIVERY"),
        ("CUST-PEER-MAD-2", "Madhapur", "RTE-HYD-PLANTED", "CASE-PEER-MAD-2", "TKT-PEER-MAD-2", "Delivery raledu Madhapur lane 4", "MISSED_DELIVERY"),
        ("CUST-PEER-MAD-3", "Madhapur", "RTE-HYD-PLANTED", "CASE-PEER-MAD-3", "TKT-PEER-MAD-3", "No milk packet at gate today morning", "MISSED_DELIVERY"),
    ]
    for pcid, area, rid, case_id, tid, txt, cat in peer_area_cases:
        conn.execute(
            """INSERT OR IGNORE INTO customers
            (customer_id, display_name, phone_masked, email, city, area, default_route_id, preferred_language, customer_segment, synthetic_record)
            VALUES (?, ?, '+91-9XXXX-XX9999', 'peer@demo.invalid', 'Hyderabad', ?, ?, 'en', 'subscriber', 1)""",
            (pcid, f"Neighbor {pcid}", area, rid),
        )
        _seed_prior_case(conn, pcid, case_id, tid, "Hyderabad", txt, cat, "2026-12-09T07:15:00+05:30")

    # Prior history for Ananya (2 prior missed deliveries -> 3rd triggers Area Escalation)
    _seed_prior_case(conn, "CUST-DEMO-AREA", "CASE-D-AREA-P1", "TKT-D-AREA-P1", "Hyderabad", "Milk not delivered on Dec 5", "MISSED_DELIVERY", "2026-12-05T07:30:00+05:30")
    _seed_prior_case(conn, "CUST-DEMO-AREA", "CASE-D-AREA-P2", "TKT-D-AREA-P2", "Hyderabad", "Missed drop again in Madhapur", "MISSED_DELIVERY", "2026-12-07T07:40:00+05:30")

    # Prior history for Vikram (3 prior packaging damage claims -> triggers Policy Misuse Decline)
    _seed_prior_case(conn, "CUST-DEMO-MISUSE", "CASE-D-MIS-P1", "TKT-D-MIS-P1", "Hyderabad", "Pouch leaking slightly", "PACKAGING_DAMAGE", "2026-12-02T07:30:00+05:30")
    _seed_prior_case(conn, "CUST-DEMO-MISUSE", "CASE-D-MIS-P2", "TKT-D-MIS-P2", "Hyderabad", "Packet torn at corner", "PACKAGING_DAMAGE", "2026-12-05T07:30:00+05:30")
    _seed_prior_case(conn, "CUST-DEMO-MISUSE", "CASE-D-MIS-P3", "TKT-D-MIS-P3", "Hyderabad", "Seal damaged again", "PACKAGING_DAMAGE", "2026-12-09T07:30:00+05:30")

    # Prior history for Rohan (3 prior missed deliveries in clean Indiranagar -> Tamper Risk)
    _seed_prior_case(conn, "CUST-DEMO-TAMPER", "CASE-D-TMP-P1", "TKT-D-TMP-P1", "Bengaluru", "Milk missing from gate", "MISSED_DELIVERY", "2026-12-03T07:30:00+05:30")
    _seed_prior_case(conn, "CUST-DEMO-TAMPER", "CASE-D-TMP-P2", "TKT-D-TMP-P2", "Bengaluru", "Packet not found today", "MISSED_DELIVERY", "2026-12-06T07:30:00+05:30")
    _seed_prior_case(conn, "CUST-DEMO-TAMPER", "CASE-D-TMP-P3", "TKT-D-TMP-P3", "Bengaluru", "Missed delivery claim", "MISSED_DELIVERY", "2026-12-09T07:30:00+05:30")

    # Seed persisted chat sessions, messages, agent traces, and a human QA conclusion for rich out-of-the-box demo state
    _seed_rich_session_and_qa(conn)


def _seed_rich_session_and_qa(conn: sqlite3.Connection) -> None:
    """Seed persisted session history, agent_runs trace, and human QA conclusion idempotently."""
    if not conn.execute("SELECT 1 FROM chat_sessions WHERE session_id = 'SESS-DEMO-AREA-1'").fetchone():
        conn.execute(
            """
            INSERT INTO chat_sessions (
                session_id, customer_id, title, active_case_id, status,
                message_count, last_message_preview, created_at_utc, updated_at_utc
            ) VALUES ('SESS-DEMO-AREA-1', 'CUST-DEMO-AREA', 'Missed Delivery · Madhapur', 'CASE-D-AREA-P2', 'RESOLVED', 2, 'Missed drop again in Madhapur', '2026-12-07T02:10:00Z', '2026-12-07T02:15:00Z')
            """
        )
        conn.execute(
            """
            INSERT INTO chat_messages (session_id, sender, message_text, case_id, meta_json, created_at_utc)
            VALUES ('SESS-DEMO-AREA-1', 'customer', 'Missed drop again in Madhapur', 'CASE-D-AREA-P2', '{"ticket_id":"TKT-D-AREA-P2"}', '2026-12-07T02:10:00Z')
            """
        )
        conn.execute(
            """
            INSERT INTO chat_messages (session_id, sender, message_text, case_id, meta_json, created_at_utc)
            VALUES ('SESS-DEMO-AREA-1', 'assistant', 'Logged CASE-D-AREA-P2 and verified route RTE-HYD-PLANTED delivery record.', 'CASE-D-AREA-P2', '{"case_id":"CASE-D-AREA-P2","status":"RESOLVED"}', '2026-12-07T02:15:00Z')
            """
        )

    if not conn.execute("SELECT 1 FROM agent_runs WHERE run_id = 'RUN-SEED-AREA-P2'").fetchone():
        steps = [
            {"step": "1_INTAKE_AND_SESSION", "status": "COMPLETED", "latency_ms": 4.2, "tools": ["ingest_interaction", "ensure_session"], "summary": "Session SESS-DEMO-AREA-1 -> CASE-D-AREA-P2"},
            {"step": "2_MULTILINGUAL_UNDERSTANDING", "status": "COMPLETED", "latency_ms": 6.1, "tools": ["ai_gateway:seed"], "summary": "lang=en, cat=MISSED_DELIVERY, urgency=MEDIUM"},
            {"step": "3_CONTEXT_PORT_LOOKUPS", "status": "COMPLETED", "latency_ms": 3.5, "tools": ["CustomerLookupPort", "OrderLookupPort", "RouteRiderLookupPort"], "summary": "route=RTE-HYD-PLANTED verified"},
            {"step": "4_PATTERN_AND_EXPOSURE_RADAR", "status": "COMPLETED", "latency_ms": 5.0, "tools": ["analyze_patterns"], "summary": "Prior area complaints logged"},
            {"step": "5_POLICY_AND_AUTONOMY_ROUTING", "status": "COMPLETED", "latency_ms": 3.8, "tools": ["evaluate_policy", "RefundOrReplacementPort:DISABLED"], "summary": "tier=L2_GUIDED_AGENT_DRAFT"},
        ]
        conn.execute(
            """
            INSERT INTO agent_runs (
                run_id, case_id, ticket_id, autonomy_tier, final_disposition,
                total_latency_ms, steps_json, created_at_utc
            ) VALUES ('RUN-SEED-AREA-P2', 'CASE-D-AREA-P2', 'TKT-D-AREA-P2', 'L2_GUIDED_AGENT_DRAFT', 'RESOLVED', 23, ?, '2026-12-07T02:15:00Z')
            """,
            (json.dumps(steps),),
        )

    if not conn.execute("SELECT 1 FROM qa_conclusions WHERE case_id = 'CASE-D-AREA-P1'").fetchone():
        conn.execute(
            """
            INSERT INTO qa_conclusions (
                case_id, reviewer_id, reviewer_role, finding_status, checklist_json,
                conclusion_notes, is_human_authored, created_at_utc
            ) VALUES (
                'CASE-D-AREA-P1', 'qa-lead-01', 'qa_reviewer', 'CONFIRMED_OPERATIONAL_ISSUE',
                '{"visual_pack_inspected": true, "batch_trace_checked": true, "customer_claim_reviewed": true}',
                'Corroborated route-level morning handoff delay on RTE-HYD-PLANTED across Madhapur cluster.',
                1, '2026-12-06T09:00:00Z'
            )
            """
        )


def _seed_prior_case(
    conn: sqlite3.Connection,
    customer_id: str,
    case_id: str,
    ticket_id: str,
    city: str,
    text: str,
    category: str,
    created_at: str,
) -> None:
    if conn.execute("SELECT 1 FROM cases WHERE case_id = ?", (case_id,)).fetchone():
        return
    conn.execute(
        """INSERT INTO cases (case_id, customer_id, status, channel, city, created_at_ist, updated_at_ist, synthetic_record)
        VALUES (?, ?, 'RESOLVED', 'sid_app', ?, ?, ?, 1)""",
        (case_id, customer_id, city, created_at, created_at),
    )
    conn.execute(
        """INSERT INTO interactions (ticket_id, case_id, contact_sequence, is_repeat_contact, channel, city, complaint_text, created_at_ist, source_system, synthetic_record)
        VALUES (?, ?, 1, 0, 'sid_app', ?, ?, ?, 'SYNTHETIC_DEMO_SEED', 1)""",
        (ticket_id, case_id, city, text, created_at),
    )
    conn.execute(
        """INSERT INTO understanding_outputs
        (ticket_id, case_id, language_code, category, urgency, food_safety_cue, natural_variation_cue, confidence, model_provider, model_version, prompt_hash, created_at)
        VALUES (?, ?, 'en', ?, 'MEDIUM', 0, 0, 0.90, 'seed', '1.0', 'seed', ?)""",
        (ticket_id, case_id, category, created_at),
    )
