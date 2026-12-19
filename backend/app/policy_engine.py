"""Deterministic Policy Engine for ResolveIQ Phase 3.

Evaluates effective-dated demo policy rules against verified context and
complaint understanding. Never invents refund amounts or executes payments.
"""

import sqlite3
from typing import Any, Optional

from pydantic import BaseModel, Field

from .ai_gateway import UnderstandingResult
from .context_resolver import ContextResolution


class PolicyCheck(BaseModel):
    condition: str
    observed_value: str
    expected_value: str
    result: str  # PASS | FAIL | UNRESOLVED
    source: str
    missing_proof: Optional[str] = None


class PolicyEvaluation(BaseModel):
    recommendation: str
    outcome: str = "DEMO_POLICY_ONLY"  # ELIGIBLE_FOR_REMEDY | NOT_ELIGIBLE | INSUFFICIENT_EVIDENCE | QA_REVIEW_REQUIRED | POLICY_NOT_CONFIGURED | DEMO_POLICY_ONLY | CONFLICTING_RULES
    reason_codes: list[str]
    policy_id: str
    policy_version: str
    policy_status: str = "DEMO_ONLY"
    source_status: str
    effective_from: str = "2026-01-01"
    effective_to: Optional[str] = None
    source_clause: str = "DEMO_RULE"
    supporting_evidence_refs: list[str]
    missing_information: list[str]
    checks: list[PolicyCheck] = Field(default_factory=list)
    permitted_remedy: str = "HUMAN_REVIEW_ONLY"
    required_approver: str
    autonomy_level: str  # L0 | L1 | L2 | L3
    human_review_required: bool
    decision_confidence: float
    limitations: list[str]


def _select_rules_for_category(
    conn: sqlite3.Connection, category: str, order_date: Optional[str]
) -> list[sqlite3.Row]:
    """Select effective-dated rules for category based on order_date."""
    if order_date:
        return conn.execute(
            """
            SELECT * FROM policy_rules
            WHERE category = ?
              AND effective_from <= ?
              AND (effective_to IS NULL OR effective_to >= ?)
            ORDER BY effective_from DESC
            """,
            (category, order_date, order_date),
        ).fetchall()
    return conn.execute(
        """
        SELECT * FROM policy_rules
        WHERE category = ?
        ORDER BY effective_from DESC
        """,
        (category,),
    ).fetchall()


def _select_rule_for_category(
    conn: sqlite3.Connection, category: str, order_date: Optional[str]
) -> Optional[sqlite3.Row]:
    rows = _select_rules_for_category(conn, category, order_date)
    return rows[0] if rows else None


def evaluate_policy(
    conn: sqlite3.Connection,
    understanding: UnderstandingResult,
    context: ContextResolution,
    has_attachment: bool = False,
) -> PolicyEvaluation:
    """Deterministically evaluate policy eligibility, escalations, and abstentions."""
    limitations = [
        "Demo policy rules are illustrative (DEMO_ASSUMPTION_NOT_OFFICIAL), not Sid's Farm official policy.",
        "No autonomous refund, credit, denial, or food-safety certification is permitted.",
    ]
    evidence_refs: list[str] = []
    if context.order_id:
        evidence_refs.append(f"order:{context.order_id}")
    if context.delivery_id:
        evidence_refs.append(f"delivery:{context.delivery_id}")
    if context.batch_id:
        evidence_refs.append(f"batch:{context.batch_id}")
    if has_attachment:
        evidence_refs.append(f"attachment:{understanding.ticket_id}")

    missing_info: list[str] = []
    reason_codes: list[str] = []
    checks: list[PolicyCheck] = []

    # 1. Conservative Food-Safety Triage (never suppressed by low confidence or missing context)
    if understanding.food_safety_cue or understanding.category == "FOOD_SAFETY_CONCERN":
        rule = _select_rule_for_category(conn, "FOOD_SAFETY_CONCERN", context.order_date)
        checks.append(
            PolicyCheck(
                condition="Food safety cue detected",
                observed_value=", ".join(understanding.safety_cues) or "FOOD_SAFETY_CONCERN",
                expected_value="Zero safety cues",
                result="FAIL",
                source="ai_understanding",
                missing_proof="qa_lab_or_visual_inspection",
            )
        )
        return PolicyEvaluation(
            recommendation="URGENT_QA_ESCALATION",
            outcome="QA_REVIEW_REQUIRED",
            reason_codes=["FOOD_SAFETY_CUE_DETECTED", "QA_DISPOSITION_REQUIRED"],
            policy_id=rule["rule_id"] if rule else "D-001",
            policy_version=rule["version"] if rule else "demo-v1",
            policy_status="DEMO_ONLY",
            source_status=rule["source_status"] if rule else "DEMO_ASSUMPTION_NOT_OFFICIAL",
            effective_from=rule["effective_from"] if rule else "2026-01-01",
            effective_to=rule["effective_to"] if rule else None,
            source_clause=f"{rule['rule_id'] if rule else 'D-001'}: {rule['condition'] if rule else 'Food safety triage'}",
            supporting_evidence_refs=evidence_refs,
            missing_information=["qa_lab_or_visual_inspection"]
            + (["verified_order_context"] if context.match_status != "VERIFIED" else []),
            checks=checks,
            permitted_remedy="QA_HOLD_AND_HUMAN_INSPECTION",
            required_approver="QA_REVIEWER",
            autonomy_level="L2",
            human_review_required=True,
            decision_confidence=understanding.confidence,
            limitations=limitations
            + ["AI/image observation cannot certify food safety; human QA disposition mandatory."],
        )

    # 2. Missing or Ambiguous Context -> Abstain from consequential remedy
    if context.match_status != "VERIFIED":
        missing_info.append("verified_order_or_delivery_reference")
        reason_codes.append(f"CONTEXT_{context.match_status}")
        checks.append(
            PolicyCheck(
                condition="Verified order & delivery context",
                observed_value=context.match_status,
                expected_value="VERIFIED",
                result="UNRESOLVED",
                source="context_resolver",
                missing_proof="verified_order_or_delivery_reference",
            )
        )
        return PolicyEvaluation(
            recommendation="ABSTAIN_MANUAL_CONTEXT_VERIFICATION",
            outcome="INSUFFICIENT_EVIDENCE",
            reason_codes=reason_codes,
            policy_id="D-010",
            policy_version="demo-v1",
            policy_status="DEMO_ONLY",
            source_status="DEMO_ASSUMPTION_NOT_OFFICIAL",
            source_clause="D-010: Context verification required before remedy",
            supporting_evidence_refs=evidence_refs,
            missing_information=missing_info,
            checks=checks,
            permitted_remedy="REQUEST_ORDER_INFO_OR_AGENT_REVIEW",
            required_approver="SUPPORT_AGENT",
            autonomy_level="L1",
            human_review_required=True,
            decision_confidence=0.0,
            limitations=limitations
            + [context.abstention_reason or "Verified order context required before policy remedy."],
        )

    checks.append(
        PolicyCheck(
            condition="Verified order & delivery context",
            observed_value=f"{context.order_id} ({context.match_method})",
            expected_value="VERIFIED",
            result="PASS",
            source="context_resolver",
        )
    )

    # 3. Effective-dated policy lookup
    matching_rules = _select_rules_for_category(conn, understanding.category, context.order_date)
    if not matching_rules:
        checks.append(
            PolicyCheck(
                condition="Active policy rule for order date",
                observed_value=f"{understanding.category} @ {context.order_date}",
                expected_value=">= 1 active rule",
                result="FAIL",
                source="policy_rules",
                missing_proof="active_policy_version_for_order_date",
            )
        )
        return PolicyEvaluation(
            recommendation="ABSTAIN_NO_ACTIVE_POLICY_FOR_DATE",
            outcome="POLICY_NOT_CONFIGURED",
            reason_codes=["POLICY_NOT_ACTIVE_FOR_ORDER_DATE"],
            policy_id="NONE",
            policy_version="NONE",
            policy_status="POLICY_NOT_CONFIGURED",
            source_status="ABSTAINED",
            source_clause="NONE",
            supporting_evidence_refs=evidence_refs,
            missing_information=["active_policy_version_for_order_date"],
            checks=checks,
            permitted_remedy="SUPERVISOR_POLICY_LOOKUP",
            required_approver="SUPPORT_AGENT",
            autonomy_level="L1",
            human_review_required=True,
            decision_confidence=0.0,
            limitations=limitations
            + [f"No active policy rule found for category {understanding.category} on order date {context.order_date}."],
        )

    # Detect conflicting rules with same effective_from date & different demo_action
    if len(matching_rules) > 1 and matching_rules[0]["effective_from"] == matching_rules[1]["effective_from"] and matching_rules[0]["demo_action"] != matching_rules[1]["demo_action"]:
        checks.append(
            PolicyCheck(
                condition="Unambiguous single active policy rule",
                observed_value=f"{matching_rules[0]['rule_id']} vs {matching_rules[1]['rule_id']}",
                expected_value="Single deterministic rule",
                result="FAIL",
                source="policy_rules",
                missing_proof="policy_owner_conflict_resolution",
            )
        )
        return PolicyEvaluation(
            recommendation="ABSTAIN_CONFLICTING_POLICY_RULES",
            outcome="CONFLICTING_RULES",
            reason_codes=["CONFLICTING_POLICY_RULES"],
            policy_id=f"{matching_rules[0]['rule_id']}|{matching_rules[1]['rule_id']}",
            policy_version=matching_rules[0]["version"],
            policy_status="CONFLICTING_RULES",
            source_status="CONFLICTING",
            source_clause=f"Conflict between {matching_rules[0]['rule_id']} and {matching_rules[1]['rule_id']}",
            supporting_evidence_refs=evidence_refs,
            missing_information=["policy_owner_conflict_resolution"],
            checks=checks,
            permitted_remedy="ESCALATE_POLICY_OWNER",
            required_approver="OPS_MANAGER",
            autonomy_level="L1",
            human_review_required=True,
            decision_confidence=0.0,
            limitations=limitations + ["Conflicting policy rules matched for the same category and effective date."],
        )

    rule = matching_rules[0]
    reason_codes.append(f"CATEGORY_{understanding.category}")
    reason_codes.append(f"POLICY_{rule['rule_id']}")
    checks.append(
        PolicyCheck(
            condition=f"Policy rule {rule['rule_id']} effective window",
            observed_value=context.order_date or "N/A",
            expected_value=f"{rule['effective_from']}..{rule['effective_to'] or 'open'}",
            result="PASS",
            source="policy_rules",
        )
    )

    # 4. Sid's Farm Natural Variation vs. Suspected Defect
    if understanding.natural_variation_cue and understanding.category == "PRODUCT_QUALITY":
        reason_codes.append("NATURAL_DAIRY_VARIATION_CUE")
        checks.append(
            PolicyCheck(
                condition="Natural dairy variation vs defect",
                observed_value="Natural variation cue present",
                expected_value="Spoilage/sourness defect",
                result="PASS",
                source="ai_understanding",
            )
        )
        return PolicyEvaluation(
            recommendation="EXPLAIN_NATURAL_VARIATION_NO_AUTO_REFUND",
            outcome="NOT_ELIGIBLE",
            reason_codes=reason_codes,
            policy_id=rule["rule_id"],
            policy_version=rule["version"],
            policy_status="DEMO_ONLY",
            source_status=rule["source_status"],
            effective_from=rule["effective_from"],
            effective_to=rule["effective_to"],
            source_clause=f"{rule['rule_id']}: {rule['condition']}",
            supporting_evidence_refs=evidence_refs,
            missing_information=[],
            checks=checks,
            permitted_remedy="EDUCATION_REPLY_ONLY",
            required_approver="SUPPORT_AGENT",
            autonomy_level="L2",
            human_review_required=True,
            decision_confidence=understanding.confidence,
            limitations=limitations
            + ["Natural seasonal/batch variations in taste or creaminess are ineligible for automatic refund under reference policy."],
        )

    # 5. Quick-Commerce Partner Fulfilment Ownership
    if context.channel_ownership == "PARTNER_FULFILLED_QUICK_COMMERCE":
        reason_codes.append("PARTNER_FULFILLED_QUICK_COMMERCE")
        if understanding.category in {"MISSED_DELIVERY", "DELAYED_DELIVERY", "SHORT_DELIVERY", "PACKAGING_DAMAGE", "BILLING_PAYMENT"}:
            checks.append(
                PolicyCheck(
                    condition="Fulfilment channel ownership",
                    observed_value=context.channel_ownership,
                    expected_value="DIRECT_SIDS_FARM",
                    result="FAIL",
                    source="context_resolver",
                )
            )
            return PolicyEvaluation(
                recommendation="ROUTE_TO_QUICK_COMMERCE_PARTNER_WITH_BATCH_LOG",
                outcome="DEMO_POLICY_ONLY",
                reason_codes=reason_codes,
                policy_id=rule["rule_id"],
                policy_version=rule["version"],
                policy_status="DEMO_ONLY",
                source_status=rule["source_status"],
                effective_from=rule["effective_from"],
                effective_to=rule["effective_to"],
                source_clause=f"{rule['rule_id']}: {rule['condition']}",
                supporting_evidence_refs=evidence_refs,
                missing_information=[],
                checks=checks,
                permitted_remedy="PARTNER_APP_REROUTE_AND_BATCH_LOG",
                required_approver="SUPPORT_AGENT",
                autonomy_level="L2",
                human_review_required=True,
                decision_confidence=understanding.confidence,
                limitations=limitations
                + ["Order fulfilled via quick-commerce partner; partner owns delivery/refund execution while Sid's Farm retains product/batch quality signal."],
            )

    # 6. Evidence completeness check for quality / packaging / wrong product
    has_missing_photo = False
    if understanding.category in {"PRODUCT_QUALITY", "PACKAGING_DAMAGE", "WRONG_PRODUCT"} and not has_attachment:
        missing_info.append("photo_evidence")
        reason_codes.append("MISSING_PHOTO_EVIDENCE")
        has_missing_photo = True
        checks.append(
            PolicyCheck(
                condition="Photo evidence attached",
                observed_value="Missing",
                expected_value="Image attachment",
                result="FAIL",
                source="attachments",
                missing_proof="photo_evidence",
            )
        )
    elif has_attachment:
        checks.append(
            PolicyCheck(
                condition="Photo evidence attached",
                observed_value="Present",
                expected_value="Image attachment",
                result="PASS",
                source="attachments",
            )
        )

    # 7. Replacement availability check (batch QA status)
    recommendation = rule["demo_action"]
    required_approver = rule["human_owner"]
    if context.batch_qa_status and context.batch_qa_status != "RELEASED":
        reason_codes.append(f"BATCH_QA_{context.batch_qa_status}")
        if recommendation == "REPLACEMENT_REVIEW":
            recommendation = "REPLACEMENT_UNAVAILABLE_ESCALATE_QA_OR_CREDIT_REVIEW"
            required_approver = "QA_REVIEWER"

    if understanding.category == "PRODUCT_QUALITY":
        required_approver = "QA_REVIEWER"
    elif understanding.category in {"MISSED_DELIVERY", "DELAYED_DELIVERY"}:
        required_approver = "OPS_MANAGER"

    outcome = "INSUFFICIENT_EVIDENCE" if has_missing_photo else "DEMO_POLICY_ONLY"
    if understanding.category == "PRODUCT_QUALITY" and required_approver == "QA_REVIEWER":
        outcome = "QA_REVIEW_REQUIRED" if not has_missing_photo else "INSUFFICIENT_EVIDENCE"

    return PolicyEvaluation(
        recommendation=recommendation,
        outcome=outcome,
        reason_codes=reason_codes,
        policy_id=rule["rule_id"],
        policy_version=rule["version"],
        policy_status="DEMO_ONLY",
        source_status=rule["source_status"],
        effective_from=rule["effective_from"],
        effective_to=rule["effective_to"],
        source_clause=f"{rule['rule_id']}: {rule['condition']}",
        supporting_evidence_refs=evidence_refs,
        missing_information=missing_info,
        checks=checks,
        permitted_remedy=recommendation,
        required_approver=required_approver,
        autonomy_level="L2",
        human_review_required=True,
        decision_confidence=understanding.confidence,
        limitations=limitations,
    )
