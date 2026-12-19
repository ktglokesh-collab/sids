"""Deterministic Context Resolver for Phase 2 (P3 Resolve Context).

Resolves customer, order, order line, product, batch, delivery, route, and rider
from verified sources. Abstains cleanly when identifiers are missing or ambiguous.
"""

import sqlite3
from datetime import datetime, timezone
from typing import Optional

from pydantic import BaseModel


class ContextResolution(BaseModel):
    ticket_id: str
    case_id: str
    match_status: str  # VERIFIED | AMBIGUOUS | MISSING_CONTEXT
    match_method: str
    match_confidence: float
    abstention_reason: Optional[str] = None
    channel: str
    channel_ownership: str  # DIRECT_SIDS_FARM | PARTNER_FULFILLED_QUICK_COMMERCE
    customer_id: Optional[str] = None
    order_id: Optional[str] = None
    order_date: Optional[str] = None
    order_status: Optional[str] = None
    city: Optional[str] = None
    product_id: Optional[str] = None
    product_name: Optional[str] = None
    batch_id: Optional[str] = None
    batch_qa_status: Optional[str] = None
    quantity_ordered: Optional[int] = None
    delivery_id: Optional[str] = None
    delivery_status: Optional[str] = None
    route_id: Optional[str] = None
    rider_id: Optional[str] = None
    pod_timestamp_ist: Optional[str] = None
    promised_window_end_ist: Optional[str] = None
    source_system: str = "SYNTHETIC_OMS_AND_DELIVERY"
    retrieved_at_utc: str


def resolve_context(
    conn: sqlite3.Connection,
    ticket_id: str,
    extracted_order_ref: Optional[str] = None,
) -> ContextResolution:
    """Resolve verified operational context for a ticket, or abstain if missing/ambiguous."""
    now_utc = datetime.now(timezone.utc).isoformat()
    inter = conn.execute(
        "SELECT * FROM interactions WHERE ticket_id = ?", (ticket_id,)
    ).fetchone()
    if not inter:
        raise ValueError(f"Interaction {ticket_id} not found")

    channel = inter["channel"] or "sid_app"
    ownership = (
        "PARTNER_FULFILLED_QUICK_COMMERCE"
        if channel == "quick_commerce"
        else "DIRECT_SIDS_FARM"
    )

    candidate_order_id = inter["customer_provided_order_ref"] or extracted_order_ref

    if candidate_order_id:
        order = conn.execute(
            "SELECT * FROM orders WHERE order_id = ?", (candidate_order_id,)
        ).fetchone()
        if order:
            oi = conn.execute(
                """
                SELECT oi.*, p.product_name, b.qa_status
                FROM order_items oi
                LEFT JOIN products p ON p.product_id = oi.product_id
                LEFT JOIN batches b ON b.batch_id = oi.batch_id
                WHERE oi.order_id = ?
                LIMIT 1
                """,
                (order["order_id"],),
            ).fetchone()
            dlv = conn.execute(
                "SELECT * FROM deliveries WHERE order_id = ? LIMIT 1",
                (order["order_id"],),
            ).fetchone()
            return ContextResolution(
                ticket_id=ticket_id,
                case_id=inter["case_id"],
                match_status="VERIFIED",
                match_method="EXACT_ORDER_REFERENCE",
                match_confidence=1.0,
                channel=channel,
                channel_ownership=ownership,
                customer_id=order["customer_id"],
                order_id=order["order_id"],
                order_date=order["scheduled_delivery_date"],
                order_status=order["order_status"],
                city=order["city"],
                product_id=oi["product_id"] if oi else None,
                product_name=oi["product_name"] if oi else None,
                batch_id=oi["batch_id"] if oi else None,
                batch_qa_status=oi["qa_status"] if oi else None,
                quantity_ordered=oi["quantity_ordered"] if oi else None,
                delivery_id=dlv["delivery_id"] if dlv else None,
                delivery_status=dlv["delivery_status"] if dlv else None,
                route_id=dlv["route_id"] if dlv else None,
                rider_id=dlv["rider_id"] if dlv else None,
                pod_timestamp_ist=dlv["pod_timestamp_ist"] if dlv else None,
                promised_window_end_ist=dlv["promised_window_end_ist"] if dlv else None,
                retrieved_at_utc=now_utc,
            )

        return ContextResolution(
            ticket_id=ticket_id,
            case_id=inter["case_id"],
            match_status="AMBIGUOUS",
            match_method="UNVERIFIED_ORDER_REFERENCE",
            match_confidence=0.0,
            abstention_reason=f"Order reference '{candidate_order_id}' not found in OMS; manual verification required.",
            channel=channel,
            channel_ownership=ownership,
            city=inter["city"],
            retrieved_at_utc=now_utc,
        )

    # Abstain when no order reference is present (never guess)
    return ContextResolution(
        ticket_id=ticket_id,
        case_id=inter["case_id"],
        match_status="MISSING_CONTEXT",
        match_method="NONE",
        match_confidence=0.0,
        abstention_reason="No verified order or invoice reference provided; abstaining from auto-linking.",
        channel=channel,
        channel_ownership=ownership,
        city=inter["city"],
        retrieved_at_utc=now_utc,
    )
