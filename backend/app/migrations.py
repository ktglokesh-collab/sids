"""Idempotent additive database migrations for ResolveIQ v3."""

import hashlib
import json
import sqlite3
from datetime import datetime, timezone


def _existing_columns(conn: sqlite3.Connection, table: str) -> set[str]:
    rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
    return {r["name"] for r in rows}


def _add_column_if_missing(
    conn: sqlite3.Connection, table: str, column: str, definition: str
) -> None:
    if column not in _existing_columns(conn, table):
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def run_migrations(conn: sqlite3.Connection) -> None:
    """Apply additive v3 schema upgrades safely without dropping existing data."""
    # 1. Extend existing cases table with optimistic locking & queue metadata
    _add_column_if_missing(conn, "cases", "version", "INTEGER NOT NULL DEFAULT 1")
    _add_column_if_missing(conn, "cases", "urgency", "TEXT DEFAULT 'P2'")
    _add_column_if_missing(conn, "cases", "predicted_category", "TEXT")
    _add_column_if_missing(conn, "cases", "language_code", "TEXT")
    _add_column_if_missing(conn, "cases", "assigned_to", "TEXT")
    _add_column_if_missing(conn, "cases", "qa_escalated", "INTEGER NOT NULL DEFAULT 0")
    _add_column_if_missing(conn, "cases", "resolved_at_utc", "TEXT")

    # 2. Extend understanding_outputs and policy_recommendations
    _add_column_if_missing(conn, "understanding_outputs", "details_json", "TEXT")
    _add_column_if_missing(conn, "policy_recommendations", "checks_json", "TEXT")

    # 3. Create new v3 tables
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS policy_versions (
            policy_version_id TEXT PRIMARY KEY,
            policy_name TEXT NOT NULL,
            version_label TEXT NOT NULL,
            source_and_owner TEXT NOT NULL,
            status TEXT NOT NULL CHECK(status IN (
                'DRAFT','APPROVED','RETIRED','PUBLIC_REFERENCE_ONLY','DEMO_ONLY'
            )),
            effective_from TEXT NOT NULL,
            effective_to TEXT,
            sales_channel_scope TEXT DEFAULT 'ALL',
            region_scope TEXT DEFAULT 'ALL',
            source_document_ref TEXT,
            content_hash TEXT NOT NULL,
            created_by TEXT NOT NULL,
            created_at_utc TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS dispatches (
            dispatch_id TEXT PRIMARY KEY,
            order_id TEXT,
            dispatch_location TEXT,
            dispatched_at_ist TEXT,
            source_system TEXT DEFAULT 'SYNTHETIC_DISPATCH',
            synthetic_record INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS dispatch_items (
            dispatch_item_id TEXT PRIMARY KEY,
            dispatch_id TEXT NOT NULL,
            order_item_id TEXT,
            batch_id TEXT,
            quantity_dispatched INTEGER NOT NULL,
            synthetic_record INTEGER DEFAULT 1,
            FOREIGN KEY (dispatch_id) REFERENCES dispatches(dispatch_id)
        );

        CREATE TABLE IF NOT EXISTS source_context_snapshots (
            snapshot_id INTEGER PRIMARY KEY AUTOINCREMENT,
            case_id TEXT NOT NULL,
            entity_type TEXT NOT NULL,
            entity_id TEXT NOT NULL,
            source_system TEXT NOT NULL,
            source_record_id TEXT NOT NULL,
            match_method TEXT NOT NULL,
            match_confidence REAL NOT NULL,
            freshness_status TEXT NOT NULL,
            source_label TEXT NOT NULL,
            snapshot_hash TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            retrieved_at_utc TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS attachments_storage (
            attachment_id TEXT PRIMARY KEY,
            case_id TEXT,
            ticket_id TEXT,
            original_filename TEXT,
            media_type TEXT NOT NULL,
            byte_size INTEGER NOT NULL,
            width INTEGER,
            height INTEGER,
            sha256 TEXT NOT NULL,
            storage_path TEXT NOT NULL,
            thumbnail_path TEXT,
            exif_stripped INTEGER NOT NULL DEFAULT 1,
            scan_status TEXT NOT NULL DEFAULT 'CLEAN_LOCAL_HEURISTIC',
            visual_observations_json TEXT NOT NULL DEFAULT '[]',
            ocr_text TEXT,
            ocr_confidence REAL,
            created_at_utc TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS qa_conclusions (
            conclusion_id INTEGER PRIMARY KEY AUTOINCREMENT,
            case_id TEXT NOT NULL,
            reviewer_id TEXT NOT NULL,
            reviewer_role TEXT NOT NULL,
            finding_status TEXT NOT NULL,
            checklist_json TEXT NOT NULL,
            conclusion_notes TEXT NOT NULL,
            is_human_authored INTEGER NOT NULL DEFAULT 1,
            created_at_utc TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS incident_investigations (
            incident_id TEXT PRIMARY KEY,
            entity_type TEXT NOT NULL,
            entity_id TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'OPEN',
            owner_id TEXT,
            owner_role TEXT,
            severity TEXT NOT NULL,
            unique_cases INTEGER NOT NULL,
            eligible_exposure INTEGER NOT NULL,
            observed_rate_per_1000 REAL NOT NULL,
            baseline_rate_per_1000 REAL NOT NULL,
            ci_low REAL,
            ci_high REAL,
            hypothesis TEXT,
            evidence_notes TEXT,
            disposition TEXT,
            disposition_by TEXT,
            disposition_at_utc TEXT,
            cooldown_until_utc TEXT,
            created_at_utc TEXT NOT NULL,
            updated_at_utc TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS idempotency_keys (
            idempotency_key TEXT PRIMARY KEY,
            endpoint TEXT NOT NULL,
            response_status INTEGER NOT NULL,
            response_json TEXT NOT NULL,
            created_at_utc TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS chat_sessions (
            session_id TEXT PRIMARY KEY,
            customer_id TEXT NOT NULL,
            title TEXT NOT NULL,
            active_case_id TEXT,
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            message_count INTEGER NOT NULL DEFAULT 0,
            last_message_preview TEXT,
            created_at_utc TEXT NOT NULL,
            updated_at_utc TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS chat_messages (
            message_id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            sender TEXT NOT NULL,
            message_text TEXT NOT NULL,
            case_id TEXT,
            attachment_id TEXT,
            meta_json TEXT,
            created_at_utc TEXT NOT NULL,
            FOREIGN KEY (session_id) REFERENCES chat_sessions(session_id)
        );

        CREATE TABLE IF NOT EXISTS agent_runs (
            run_id TEXT PRIMARY KEY,
            case_id TEXT NOT NULL,
            ticket_id TEXT NOT NULL,
            autonomy_tier TEXT NOT NULL,
            final_disposition TEXT NOT NULL,
            total_latency_ms INTEGER NOT NULL,
            steps_json TEXT NOT NULL,
            interpretation_json TEXT,
            created_at_utc TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS simulated_remedies (
            remedy_id TEXT PRIMARY KEY,
            case_id TEXT NOT NULL,
            customer_id TEXT NOT NULL,
            order_id TEXT NOT NULL,
            remedy_type TEXT NOT NULL,
            amount_inr REAL NOT NULL DEFAULT 0.0,
            status TEXT NOT NULL,
            policy_clause TEXT NOT NULL,
            reason TEXT NOT NULL,
            created_at_utc TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS ix_cases_queue_v3
            ON cases(status, urgency, updated_at_ist DESC);
        CREATE INDEX IF NOT EXISTS ix_interactions_case_seq
            ON interactions(case_id, contact_sequence);
        CREATE INDEX IF NOT EXISTS ix_interactions_order_ref
            ON interactions(customer_provided_order_ref);
        CREATE INDEX IF NOT EXISTS ix_order_items_order_id
            ON order_items(order_id);
        CREATE INDEX IF NOT EXISTS ix_deliveries_order_id
            ON deliveries(order_id);
        CREATE INDEX IF NOT EXISTS ix_context_snapshots_case
            ON source_context_snapshots(case_id);
        CREATE INDEX IF NOT EXISTS ix_qa_conclusions_case
            ON qa_conclusions(case_id);
        CREATE INDEX IF NOT EXISTS ix_chat_sessions_cust
            ON chat_sessions(customer_id, updated_at_utc DESC);
        CREATE INDEX IF NOT EXISTS ix_chat_messages_sess
            ON chat_messages(session_id, message_id ASC);
        CREATE INDEX IF NOT EXISTS ix_agent_runs_case
            ON agent_runs(case_id, created_at_utc DESC);
        CREATE INDEX IF NOT EXISTS ix_cases_customer_id
            ON cases(customer_id);
        CREATE INDEX IF NOT EXISTS ix_understanding_case_id
            ON understanding_outputs(case_id);
        CREATE INDEX IF NOT EXISTS ix_order_items_batch_id
            ON order_items(batch_id);
        CREATE INDEX IF NOT EXISTS ix_customers_area_route
            ON customers(area, default_route_id);
        CREATE INDEX IF NOT EXISTS ix_agent_runs_tier
            ON agent_runs(autonomy_tier, final_disposition);
        """
    )

    _add_column_if_missing(conn, "agent_runs", "interpretation_json", "TEXT")

    # 4. Seed baseline policy_versions (DEMO_ONLY + PUBLIC_REFERENCE_ONLY conflict note)
    now_utc = datetime.now(timezone.utc).isoformat()
    demo_hash = hashlib.sha256(b"sidsfarm-demo-policy-v1").hexdigest()[:16]
    pub_hash = hashlib.sha256(b"public-refund-page-2026-07-22-snapshot").hexdigest()[:16]

    conn.execute(
        """
        INSERT OR IGNORE INTO policy_versions (
            policy_version_id, policy_name, version_label, source_and_owner,
            status, effective_from, effective_to, sales_channel_scope, region_scope,
            source_document_ref, content_hash, created_by, created_at_utc
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "PV-DEMO-V1",
            "ResolveIQ Competition Demo Policy",
            "demo-v1",
            "ResolveIQ Demo Configuration (Unapproved for Production)",
            "DEMO_ONLY",
            "2026-01-01",
            None,
            "ALL",
            "ALL",
            "data/synthetic/configuration/demo_policy_rules.csv",
            demo_hash,
            "system-seed",
            now_utc,
        ),
    )
    conn.execute(
        """
        INSERT OR IGNORE INTO policy_versions (
            policy_version_id, policy_name, version_label, source_and_owner,
            status, effective_from, effective_to, sales_channel_scope, region_scope,
            source_document_ref, content_hash, created_by, created_at_utc
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "PV-PUBLIC-REF-2026-07-22",
            "Public Website Refund Snapshot (Conflicting Versions Observed)",
            "public-ref-2026-07-22",
            "Public Web Capture (Unverified Internal Enforceability)",
            "PUBLIC_REFERENCE_ONLY",
            "2026-07-22",
            None,
            "DIRECT_WEB",
            "IN-TS-KA",
            "https://sidsfarm.com/refund-policy (public snapshot; requires Sid's Farm policy owner sign-off)",
            pub_hash,
            "system-seed",
            now_utc,
        ),
    )
    conn.commit()
