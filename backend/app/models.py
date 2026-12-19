"""Canonical Pydantic models and RBAC definitions for ResolveIQ."""

from enum import Enum
from typing import Any, Optional
from pydantic import BaseModel, Field


class Role(str, Enum):
    CUSTOMER = "customer"
    AGENT = "agent"
    OPS_MANAGER = "ops_manager"
    QA_REVIEWER = "qa_reviewer"
    ADMIN = "admin"


class ActorContext(BaseModel):
    role: Role
    actor_id: str = "demo-actor"
    customer_id: Optional[str] = None


class ClassifierPayload(BaseModel):
    """Strict model-facing payload: excludes customer/order IDs and gold labels."""

    ticket_id: str
    complaint_text: str
    has_attachment: bool = False


class InteractionIngestRequest(BaseModel):
    ticket_id: str
    case_id: Optional[str] = None
    parent_ticket_id: Optional[str] = None
    contact_sequence: int = 1
    is_repeat_contact: bool = False
    customer_provided_order_ref: Optional[str] = None
    invoice_ref: Optional[str] = None
    channel: str = "sid_app"
    city: Optional[str] = None
    complaint_text: str
    created_at_ist: str
    reported_delivery_date: Optional[str] = None
    has_attachment: bool = False
    attachment_id: Optional[str] = None
    reported_units_missing: int = 0
    reported_refund_amount_inr: float = 0.0
    source_system: str = "SYNTHETIC_CHANNEL_ADAPTER"
    synthetic_record: bool = True
    customer_id: Optional[str] = None


class InteractionOut(BaseModel):
    ticket_id: str
    case_id: str
    parent_ticket_id: Optional[str] = None
    contact_sequence: int
    is_repeat_contact: bool
    channel: str
    city: Optional[str] = None
    complaint_text: str
    created_at_ist: str
    has_attachment: bool
    attachment_id: Optional[str] = None
    source_system: str


class CaseSummaryOut(BaseModel):
    case_id: str
    customer_id: Optional[str] = None
    status: str
    channel: str
    city: Optional[str] = None
    interaction_count: int
    latest_ticket_id: str
    latest_complaint_text: str
    created_at_ist: str
    updated_at_ist: str
    synthetic_record: bool = True


class CaseDetailOut(BaseModel):
    case: CaseSummaryOut
    interactions: list[InteractionOut]
    customer_safe_status: dict[str, Any]
    internal_notes: Optional[list[dict[str, Any]]] = None
    context_snapshot: Optional[dict[str, Any]] = None


class PolicyRuleOut(BaseModel):
    rule_id: str
    category: str
    condition: str
    demo_action: str
    auto_execution: str
    human_owner: str
    source_status: str
    effective_from: str
    effective_to: Optional[str] = None
    version: str = "demo-v1"


class AuditEventOut(BaseModel):
    event_id: int
    entity_type: str
    entity_id: str
    action: str
    actor_role: str
    actor_id: str
    details_json: str
    created_at: str
