"""Case Resolution & Approval State Machine for ResolveIQ Phase 3."""

from enum import Enum


class CaseStatus(str, Enum):
    NEW = "NEW"
    OPEN = "OPEN"  # Alias treated equivalent to NEW for seeded Phase 1 records
    ANALYZED = "ANALYZED"
    CONTEXT_VERIFIED = "CONTEXT_VERIFIED"
    RECOMMENDED = "RECOMMENDED"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    MODIFIED = "MODIFIED"
    REJECTED = "REJECTED"
    ESCALATED = "ESCALATED"
    RESOLVED = "RESOLVED"


class DecisionAction(str, Enum):
    APPROVE = "APPROVE"
    MODIFY = "MODIFY"
    REJECT = "REJECT"
    ESCALATE_QA = "ESCALATE_QA"
    ESCALATE_OPS = "ESCALATE_OPS"
    RESOLVE = "RESOLVE"


ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "NEW": {"ANALYZED", "ESCALATED"},
    "OPEN": {"ANALYZED", "ESCALATED"},
    "ANALYZED": {"CONTEXT_VERIFIED", "RECOMMENDED", "PENDING_APPROVAL", "ESCALATED"},
    "CONTEXT_VERIFIED": {"RECOMMENDED", "PENDING_APPROVAL", "ESCALATED"},
    "RECOMMENDED": {"PENDING_APPROVAL", "APPROVED", "MODIFIED", "REJECTED", "ESCALATED"},
    "PENDING_APPROVAL": {"APPROVED", "MODIFIED", "REJECTED", "ESCALATED"},
    "APPROVED": {"RESOLVED"},
    "MODIFIED": {"RESOLVED"},
    "REJECTED": {"RESOLVED", "ESCALATED"},
    "ESCALATED": {"APPROVED", "MODIFIED", "REJECTED", "RESOLVED"},
    "RESOLVED": set(),
}


def validate_transition(current_status: str, target_status: str) -> None:
    allowed = ALLOWED_TRANSITIONS.get(current_status, set())
    if target_status not in allowed:
        raise ValueError(
            f"Invalid state transition from '{current_status}' to '{target_status}'. "
            f"Allowed: {sorted(allowed)}"
        )


def target_status_for_action(action: DecisionAction) -> str:
    mapping = {
        DecisionAction.APPROVE: "APPROVED",
        DecisionAction.MODIFY: "MODIFIED",
        DecisionAction.REJECT: "REJECTED",
        DecisionAction.ESCALATE_QA: "ESCALATED",
        DecisionAction.ESCALATE_OPS: "ESCALATED",
        DecisionAction.RESOLVE: "RESOLVED",
    }
    return mapping[action]
