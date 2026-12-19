"""Typed Connector Ports for ResolveIQ.

Defines explicit capability contracts for external system integration.
In competition/demo mode, SyntheticDemoAdapter implements these ports
against the local SQLite synthetic dataset, clearly labeled SYNTHETIC_DEMO.
Live Sid's Farm adapters are NOT implemented without authorization.
"""

from typing import Any, Optional, Protocol, runtime_checkable
from pydantic import BaseModel


class SourceRecordEnvelope(BaseModel):
    source_label: str  # SYNTHETIC_DEMO | LIVE_VERIFIED | STALE | MISSING | CONFLICTING
    source_system: str
    source_record_id: str
    retrieved_at_utc: str
    snapshot_hash: str
    data: Optional[dict[str, Any]] = None
    reason: Optional[str] = None


class OutboundSendResult(BaseModel):
    sent: bool
    simulated: bool
    status: str  # SIMULATED_SENT | DISABLED_IN_DEMO_MODE | SENT | FAILED
    provider: str
    provider_message_id: Optional[str] = None
    note: str


class RemedyExecutionResult(BaseModel):
    executed: bool
    disabled: bool
    status: str  # DISABLED_IN_DEMO_MODE | EXECUTED | REJECTED
    reason: str


@runtime_checkable
class CustomerLookupPort(Protocol):
    def get_customer(self, customer_id: str) -> SourceRecordEnvelope: ...


@runtime_checkable
class OrderLookupPort(Protocol):
    def get_order(self, order_id: str) -> SourceRecordEnvelope: ...
    def list_order_items(self, order_id: str) -> list[SourceRecordEnvelope]: ...


@runtime_checkable
class DispatchLookupPort(Protocol):
    def get_dispatch_for_order(self, order_id: str) -> SourceRecordEnvelope: ...


@runtime_checkable
class BatchTraceabilityPort(Protocol):
    def get_batch(self, batch_id: str) -> SourceRecordEnvelope: ...


@runtime_checkable
class DeliveryLookupPort(Protocol):
    def get_delivery_for_order(self, order_id: str) -> SourceRecordEnvelope: ...


@runtime_checkable
class RouteRiderLookupPort(Protocol):
    def get_route(self, route_id: str) -> SourceRecordEnvelope: ...
    def get_rider(self, rider_id: str) -> SourceRecordEnvelope: ...


@runtime_checkable
class PolicySourcePort(Protocol):
    def get_active_policy_version(
        self, effective_date: Optional[str], channel: str = "ALL"
    ) -> SourceRecordEnvelope: ...


@runtime_checkable
class OutboundMessagePort(Protocol):
    def send_customer_reply(
        self, case_id: str, customer_id: Optional[str], message_text: str, language_code: str
    ) -> OutboundSendResult: ...


@runtime_checkable
class RefundOrReplacementPort(Protocol):
    def execute_remedy(
        self, case_id: str, order_id: str, remedy_type: str, amount_inr: float = 0.0
    ) -> RemedyExecutionResult: ...
