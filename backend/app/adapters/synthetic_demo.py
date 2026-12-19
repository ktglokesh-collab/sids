"""SyntheticDemoAdapter implementing all ResolveIQ connector ports.

Every record returned is explicitly labeled SYNTHETIC_DEMO (or MISSING).
RefundOrReplacementPort is strictly disabled in demo mode.
OutboundMessagePort records SIMULATED_SENT and never sends real messages.
"""

import hashlib
import json
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Optional

from ..ports import (
    OutboundSendResult,
    RemedyExecutionResult,
    SourceRecordEnvelope,
)


def _hash_payload(payload: dict) -> str:
    raw = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


class SyntheticDemoAdapter:
    """Local synthetic adapter backed by SQLite demo tables."""

    SOURCE_LABEL = "SYNTHETIC_DEMO"

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def get_customer(self, customer_id: str) -> SourceRecordEnvelope:
        row = self.conn.execute(
            "SELECT * FROM customers WHERE customer_id = ?", (customer_id,)
        ).fetchone()
        if not row:
            return SourceRecordEnvelope(
                source_label="MISSING",
                source_system="SYNTHETIC_CRM",
                source_record_id=customer_id,
                retrieved_at_utc=_now_utc(),
                snapshot_hash="missing",
                reason="Customer not found in synthetic demo CRM",
            )
        data = dict(row)
        return SourceRecordEnvelope(
            source_label=self.SOURCE_LABEL,
            source_system="SYNTHETIC_CRM",
            source_record_id=customer_id,
            retrieved_at_utc=_now_utc(),
            snapshot_hash=_hash_payload(data),
            data=data,
        )

    def get_order(self, order_id: str) -> SourceRecordEnvelope:
        row = self.conn.execute(
            "SELECT * FROM orders WHERE order_id = ?", (order_id,)
        ).fetchone()
        if not row:
            return SourceRecordEnvelope(
                source_label="MISSING",
                source_system="SYNTHETIC_OMS",
                source_record_id=order_id,
                retrieved_at_utc=_now_utc(),
                snapshot_hash="missing",
                reason=f"Order '{order_id}' not found in synthetic OMS",
            )
        data = dict(row)
        return SourceRecordEnvelope(
            source_label=self.SOURCE_LABEL,
            source_system="SYNTHETIC_OMS",
            source_record_id=order_id,
            retrieved_at_utc=_now_utc(),
            snapshot_hash=_hash_payload(data),
            data=data,
        )

    def list_order_items(self, order_id: str) -> list[SourceRecordEnvelope]:
        rows = self.conn.execute(
            """
            SELECT oi.*, p.product_name, p.handling_class
            FROM order_items oi
            LEFT JOIN products p ON p.product_id = oi.product_id
            WHERE oi.order_id = ?
            """,
            (order_id,),
        ).fetchall()
        now = _now_utc()
        out = []
        for r in rows:
            data = dict(r)
            out.append(
                SourceRecordEnvelope(
                    source_label=self.SOURCE_LABEL,
                    source_system="SYNTHETIC_OMS",
                    source_record_id=data["order_item_id"],
                    retrieved_at_utc=now,
                    snapshot_hash=_hash_payload(data),
                    data=data,
                )
            )
        return out

    def get_dispatch_for_order(self, order_id: str) -> SourceRecordEnvelope:
        row = self.conn.execute(
            "SELECT * FROM dispatches WHERE order_id = ? LIMIT 1", (order_id,)
        ).fetchone()
        if not row:
            # Fallback: synthesize dispatch view from order_items if dispatches table not populated for legacy 400-ticket rows
            oi = self.conn.execute(
                "SELECT order_item_id, batch_id, quantity_ordered FROM order_items WHERE order_id = ? LIMIT 1",
                (order_id,),
            ).fetchone()
            if not oi:
                return SourceRecordEnvelope(
                    source_label="MISSING",
                    source_system="SYNTHETIC_DISPATCH",
                    source_record_id=order_id,
                    retrieved_at_utc=_now_utc(),
                    snapshot_hash="missing",
                    reason="No dispatch record for order",
                )
            data = {
                "dispatch_id": f"DSP-{order_id}",
                "order_id": order_id,
                "batch_id": oi["batch_id"],
                "quantity_dispatched": oi["quantity_ordered"],
                "derived_from_order_item": True,
            }
            return SourceRecordEnvelope(
                source_label=self.SOURCE_LABEL,
                source_system="SYNTHETIC_DISPATCH",
                source_record_id=data["dispatch_id"],
                retrieved_at_utc=_now_utc(),
                snapshot_hash=_hash_payload(data),
                data=data,
            )
        data = dict(row)
        return SourceRecordEnvelope(
            source_label=self.SOURCE_LABEL,
            source_system="SYNTHETIC_DISPATCH",
            source_record_id=data["dispatch_id"],
            retrieved_at_utc=_now_utc(),
            snapshot_hash=_hash_payload(data),
            data=data,
        )

    def get_batch(self, batch_id: str) -> SourceRecordEnvelope:
        row = self.conn.execute(
            "SELECT * FROM batches WHERE batch_id = ?", (batch_id,)
        ).fetchone()
        if not row:
            return SourceRecordEnvelope(
                source_label="MISSING",
                source_system="SYNTHETIC_BATCH_QA",
                source_record_id=batch_id,
                retrieved_at_utc=_now_utc(),
                snapshot_hash="missing",
                reason=f"Batch '{batch_id}' not found",
            )
        data = dict(row)
        return SourceRecordEnvelope(
            source_label=self.SOURCE_LABEL,
            source_system="SYNTHETIC_BATCH_QA",
            source_record_id=batch_id,
            retrieved_at_utc=_now_utc(),
            snapshot_hash=_hash_payload(data),
            data=data,
        )

    def get_delivery_for_order(self, order_id: str) -> SourceRecordEnvelope:
        row = self.conn.execute(
            "SELECT * FROM deliveries WHERE order_id = ? LIMIT 1", (order_id,)
        ).fetchone()
        if not row:
            return SourceRecordEnvelope(
                source_label="MISSING",
                source_system="SYNTHETIC_DELIVERY",
                source_record_id=order_id,
                retrieved_at_utc=_now_utc(),
                snapshot_hash="missing",
                reason="No delivery record for order",
            )
        data = dict(row)
        return SourceRecordEnvelope(
            source_label=self.SOURCE_LABEL,
            source_system="SYNTHETIC_DELIVERY",
            source_record_id=data["delivery_id"],
            retrieved_at_utc=_now_utc(),
            snapshot_hash=_hash_payload(data),
            data=data,
        )

    def get_route(self, route_id: str) -> SourceRecordEnvelope:
        row = self.conn.execute(
            "SELECT * FROM routes WHERE route_id = ?", (route_id,)
        ).fetchone()
        if not row:
            return SourceRecordEnvelope(
                source_label="MISSING",
                source_system="SYNTHETIC_DISPATCH",
                source_record_id=route_id,
                retrieved_at_utc=_now_utc(),
                snapshot_hash="missing",
            )
        data = dict(row)
        return SourceRecordEnvelope(
            source_label=self.SOURCE_LABEL,
            source_system="SYNTHETIC_DISPATCH",
            source_record_id=route_id,
            retrieved_at_utc=_now_utc(),
            snapshot_hash=_hash_payload(data),
            data=data,
        )

    def get_rider(self, rider_id: str) -> SourceRecordEnvelope:
        row = self.conn.execute(
            "SELECT * FROM riders WHERE rider_id = ?", (rider_id,)
        ).fetchone()
        if not row:
            return SourceRecordEnvelope(
                source_label="MISSING",
                source_system="SYNTHETIC_DISPATCH",
                source_record_id=rider_id,
                retrieved_at_utc=_now_utc(),
                snapshot_hash="missing",
            )
        data = dict(row)
        return SourceRecordEnvelope(
            source_label=self.SOURCE_LABEL,
            source_system="SYNTHETIC_DISPATCH",
            source_record_id=rider_id,
            retrieved_at_utc=_now_utc(),
            snapshot_hash=_hash_payload(data),
            data=data,
        )

    def get_active_policy_version(
        self, effective_date: Optional[str], channel: str = "ALL"
    ) -> SourceRecordEnvelope:
        row = self.conn.execute(
            """
            SELECT * FROM policy_versions
            WHERE status IN ('APPROVED', 'DEMO_ONLY')
            ORDER BY CASE status WHEN 'APPROVED' THEN 0 ELSE 1 END, effective_from DESC
            LIMIT 1
            """
        ).fetchone()
        if not row:
            return SourceRecordEnvelope(
                source_label="MISSING",
                source_system="POLICY_REGISTRY",
                source_record_id="NONE",
                retrieved_at_utc=_now_utc(),
                snapshot_hash="missing",
                reason="No configured policy version",
            )
        data = dict(row)
        return SourceRecordEnvelope(
            source_label=data["status"],
            source_system="POLICY_REGISTRY",
            source_record_id=data["policy_version_id"],
            retrieved_at_utc=_now_utc(),
            snapshot_hash=data["content_hash"],
            data=data,
        )

    def send_customer_reply(
        self, case_id: str, customer_id: Optional[str], message_text: str, language_code: str
    ) -> OutboundSendResult:
        return OutboundSendResult(
            sent=False,
            simulated=True,
            status="SIMULATED_SENT",
            provider="SYNTHETIC_OUTBOUND_DEMO",
            provider_message_id=f"sim-{uuid.uuid4().hex[:12]}",
            note="SIMULATED CONNECTOR: Recorded locally in demo mode; no live WhatsApp/SMS/push message was sent.",
        )

    def execute_remedy(
        self, case_id: str, order_id: str, remedy_type: str, amount_inr: float = 0.0
    ) -> RemedyExecutionResult:
        return RemedyExecutionResult(
            executed=False,
            disabled=True,
            status="DISABLED_IN_DEMO_MODE",
            reason=(
                "RefundOrReplacementPort is disabled in demo mode. "
                "Requires authorized Sid's Farm payment/OMS integration and human approval."
            ),
        )
