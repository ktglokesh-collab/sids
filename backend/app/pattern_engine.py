"""Customer 360 and Area/Account Pattern Recognition Engine for ResolveIQ."""

import sqlite3
from typing import Optional

from pydantic import BaseModel


class PatternAnalysis(BaseModel):
    customer_id: str
    area: str
    route_id: Optional[str] = None
    customer_total_complaints: int
    customer_same_category_count: int
    area_other_customer_same_category_count: int
    batch_related_cases: int = 0
    pattern_verdict: str  # NORMAL | AREA_LOGISTICS_ISSUE | ISOLATED_ACCOUNT_TAMPER_RISK | POLICY_MISUSE_PACKAGING | BATCH_QUALITY_SPIKE
    explanation: str
    autonomous_resolution: bool
    escalation_target: str  # NONE | AGENT | OPS_MANAGER | QA_REVIEWER
    recommended_bot_reply: Optional[str] = None


def analyze_patterns(
    conn: sqlite3.Connection,
    customer_id: Optional[str],
    category: str,
    order_id: Optional[str] = None,
    batch_id: Optional[str] = None,
    route_id: Optional[str] = None,
    exclude_case_id: Optional[str] = None,
) -> PatternAnalysis:
    """Evaluate historical account complaints + area/route/batch peers to detect patterns."""
    area = "Hyderabad · General"
    if customer_id:
        cust = conn.execute(
            "SELECT city, area, default_route_id FROM customers WHERE customer_id = ?",
            (customer_id,),
        ).fetchone()
        if cust:
            area = cust["area"] or f"{cust['city']} · General"
            route_id = route_id or cust["default_route_id"]

    if not customer_id:
        return PatternAnalysis(
            customer_id="UNKNOWN",
            area=area,
            route_id=route_id,
            customer_total_complaints=0,
            customer_same_category_count=0,
            area_other_customer_same_category_count=0,
            pattern_verdict="NORMAL",
            explanation="Customer not identified; routing to Support Agent for manual verification.",
            autonomous_resolution=False,
            escalation_target="AGENT",
        )

    # Prior complaints by this customer (unique cases, excluding current case if provided)
    prior_rows = conn.execute(
        """
        SELECT c.case_id, COALESCE(u.category, 'OTHER') AS category
        FROM cases c
        LEFT JOIN understanding_outputs u ON u.case_id = c.case_id
        WHERE c.customer_id = ?
          AND (? IS NULL OR c.case_id != ?)
        """,
        (customer_id, exclude_case_id, exclude_case_id),
    ).fetchall()

    total_prior = len(prior_rows)
    same_cat_prior = sum(1 for r in prior_rows if r["category"] == category)

    # Other customers in the same area/route with the same category
    area_peers = conn.execute(
        """
        SELECT COUNT(DISTINCT c.customer_id) AS peer_cnt
        FROM cases c
        JOIN customers cu ON cu.customer_id = c.customer_id
        LEFT JOIN understanding_outputs u ON u.case_id = c.case_id
        WHERE c.customer_id != ?
          AND (cu.area = ? OR (? IS NOT NULL AND cu.default_route_id = ?))
          AND COALESCE(u.category, 'OTHER') = ?
        """,
        (customer_id, area, route_id, route_id, category),
    ).fetchone()
    peer_count = int(area_peers["peer_cnt"]) if area_peers else 0

    batch_cases = 0
    if batch_id:
        b_row = conn.execute(
            """
            SELECT COUNT(DISTINCT i.case_id) AS cnt
            FROM interactions i
            JOIN order_items oi ON oi.order_id = i.customer_provided_order_ref
            WHERE oi.batch_id = ?
            """,
            (batch_id,),
        ).fetchone()
        batch_cases = int(b_row["cnt"]) if b_row else 0

    # 1. Batch quality spike / Food safety -> QA + Ops
    if category == "FOOD_SAFETY_CONCERN" or (category == "PRODUCT_QUALITY" and batch_cases >= 5):
        return PatternAnalysis(
            customer_id=customer_id,
            area=area,
            route_id=route_id,
            customer_total_complaints=total_prior,
            customer_same_category_count=same_cat_prior,
            area_other_customer_same_category_count=peer_count,
            batch_related_cases=batch_cases,
            pattern_verdict="BATCH_QUALITY_SPIKE",
            explanation=(
                f"Batch {batch_id or 'linked'} has {batch_cases} related cases across customers. "
                "Immediate QA & Operations escalation."
            ),
            autonomous_resolution=False,
            escalation_target="QA_REVIEWER",
        )

    # 2. Repeated Missing / Short Delivery -> Area vs Account Tampering Split
    if category in {"MISSED_DELIVERY", "SHORT_DELIVERY"} and same_cat_prior >= 2:
        if peer_count >= 2:
            return PatternAnalysis(
                customer_id=customer_id,
                area=area,
                route_id=route_id,
                customer_total_complaints=total_prior,
                customer_same_category_count=same_cat_prior,
                area_other_customer_same_category_count=peer_count,
                pattern_verdict="AREA_LOGISTICS_ISSUE",
                explanation=(
                    f"Persistent delivery pattern: customer has {same_cat_prior} prior {category} cases, "
                    f"AND {peer_count} other customers in {area} ({route_id or 'same zone'}) reported the same issue. "
                    "Auto-escalated to Operations Team."
                ),
                autonomous_resolution=False,
                escalation_target="OPS_MANAGER",
            )
        return PatternAnalysis(
            customer_id=customer_id,
            area=area,
            route_id=route_id,
            customer_total_complaints=total_prior,
            customer_same_category_count=same_cat_prior,
            area_other_customer_same_category_count=peer_count,
            pattern_verdict="ISOLATED_ACCOUNT_TAMPER_RISK",
            explanation=(
                f"Account anomaly: customer has {same_cat_prior} prior {category} claims, "
                f"but {area} has {peer_count} peer complaints. Flagged to Agent for verification (do not auto-refund)."
            ),
            autonomous_resolution=False,
            escalation_target="AGENT",
        )

    # 3. Repeated Package Damage without area/batch issue -> Policy Misuse (Autonomous Decline)
    if category == "PACKAGING_DAMAGE" and same_cat_prior >= 2 and peer_count < 2:
        return PatternAnalysis(
            customer_id=customer_id,
            area=area,
            route_id=route_id,
            customer_total_complaints=total_prior,
            customer_same_category_count=same_cat_prior,
            area_other_customer_same_category_count=peer_count,
            pattern_verdict="POLICY_MISUSE_PACKAGING",
            explanation=(
                f"Repeat packaging-damage pattern ({same_cat_prior} prior claims on account, {peer_count} peers in {area}). "
                "Handled autonomously: replacement/refund declined politely and feedback recorded."
            ),
            autonomous_resolution=True,
            escalation_target="NONE",
            recommended_bot_reply=(
                "Thank you for sharing this feedback. We have reviewed your recent order history and prior packaging reports. "
                "Because multiple packaging claims have already been credited on this account without a wider route issue, "
                "we are unable to approve an additional replacement or refund for this order. Your feedback has been recorded "
                "with our packaging and delivery team so we ensure extra care on your next morning drop."
            ),
        )

    # 4. Basic low-risk subscription/general inquiries on clean accounts -> Autonomous AI handling
    if category in {"SUBSCRIPTION_ORDER", "OTHER"} and same_cat_prior == 0:
        return PatternAnalysis(
            customer_id=customer_id,
            area=area,
            route_id=route_id,
            customer_total_complaints=total_prior,
            customer_same_category_count=same_cat_prior,
            area_other_customer_same_category_count=peer_count,
            pattern_verdict="NORMAL",
            explanation="Routine subscription/general request on clean account; resolved autonomously by AI Concierge.",
            autonomous_resolution=True,
            escalation_target="NONE",
            recommended_bot_reply=(
                "I've checked your Sid's Farm account and recent orders. Subscription updates (pause, resume, or quantity changes) "
                "made before 10:00 PM apply to your next 4:00–7:30 AM delivery. Let me know if you'd like me to connect a specialist!"
            ),
        )

    return PatternAnalysis(
        customer_id=customer_id,
        area=area,
        route_id=route_id,
        customer_total_complaints=total_prior,
        customer_same_category_count=same_cat_prior,
        area_other_customer_same_category_count=peer_count,
        batch_related_cases=batch_cases,
        pattern_verdict="NORMAL",
        explanation="Standard single-incident complaint; routed to Support Agent with verified order & area context.",
        autonomous_resolution=False,
        escalation_target="AGENT",
    )
