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


_PRODUCT_LABEL_MAP = {
    "MILK_COW_1L": "Cow Milk (1L)",
    "MILK_BUFFALO_1L": "Buffalo Milk (1L)",
    "MILK_A2_1L": "A2 Cow Milk (1L)",
    "MILK_A2_COW_1L": "A2 Cow Milk (1L)",
    "CURD_COW_500G": "Cow Curd (500g)",
    "PANEER_200G": "Malai Paneer (200g)",
    "BUTTERMILK_500ML": "Buttermilk (500ml)",
    "GHEE_500ML": "Cow Ghee (500ml)",
    "BUTTER_100G": "Butter (100g)",
}

_DELIVERY_STATUS_MAP = {
    "NOT_DELIVERED": "Not Delivered",
    "DELIVERED": "Delivered",
    "PARTIAL_DELIVERY": "Partially Delivered",
    "DELAYED": "Delivered Late",
}


def humanize_product_name(product_id: Optional[str], product_name: Optional[str] = None) -> str:
    if product_name and not ("_" in product_name and product_name.isupper()):
        return product_name
    if product_id and product_id in _PRODUCT_LABEL_MAP:
        return _PRODUCT_LABEL_MAP[product_id]
    if product_id:
        return product_id.replace("_", " ").title()
    return "Dairy Order"


def humanize_delivery_status(status: Optional[str]) -> str:
    if not status:
        return "Status Pending"
    return _DELIVERY_STATUS_MAP.get(status, status.replace("_", " ").title())


def build_staff_interpretation(
    *,
    pattern: PatternAnalysis,
    category: str,
    delivery_status: Optional[str] = None,
    product_label: str = "Dairy Order",
    order_id: Optional[str] = None,
    batch_id: Optional[str] = None,
    has_food_safety: bool = False,
    has_missing_photo: bool = False,
    simulated_remedy: Optional[dict] = None,
) -> dict:
    """Build a crisp, layman-readable operational interpretation strictly for Support Agents / QA / Ops."""
    cat_words = category.replace("_", " ").lower()
    same_cnt = pattern.customer_same_category_count
    total_cnt = pattern.customer_total_complaints
    peer_cnt = pattern.area_other_customer_same_category_count

    if same_cnt == 0:
        personal_note = (
            f"First time reporting this issue (0 prior {cat_words} complaints; "
            f"{total_cnt} other past ticket(s) on account)."
        )
    else:
        personal_note = (
            f"Similar {cat_words} complaint repeated {same_cnt} time(s) before in this person's "
            f"history ({total_cnt} total past tickets)."
        )

    if peer_cnt >= 2:
        area_note = (
            f"Area-wide pattern: {peer_cnt} other customers in {pattern.area} "
            f"(route {pattern.route_id or 'same area'}) reported the same {cat_words} issue."
        )
    elif peer_cnt == 1:
        area_note = f"1 neighbor in {pattern.area} reported a similar issue."
    else:
        area_note = f"Isolated case — 0 other customers in {pattern.area} reported this issue."

    if order_id:
        order_note = f"{product_label} (Order {order_id}) · Morning drop: {humanize_delivery_status(delivery_status)}"
        if batch_id:
            order_note += f" · Batch {batch_id}"
    else:
        order_note = "Order ID not confirmed yet — agent check needed."

    if has_food_safety or category == "FOOD_SAFETY_CONCERN":
        headline = (
            f"Food-safety concern flagged — raised immediately to Quality Assurance (QA) "
            f"regardless of customer history ({same_cnt} prior similar)."
        )
        next_step = "Quality Assurance (QA) Lead: inspect batch retention sample and call the customer."
        routed_label = "Raised to QA"
        tone = "rose"
    elif pattern.pattern_verdict == "BATCH_QUALITY_SPIKE":
        headline = (
            f"Batch problem detected: {pattern.batch_related_cases} complaints linked to batch "
            f"{batch_id or 'current'} — raised to Quality Assurance (QA)."
        )
        next_step = "Quality Assurance (QA) Lead: inspect batch quality logs & hold dispatch if needed."
        routed_label = "Raised to QA"
        tone = "rose"
    elif pattern.pattern_verdict == "AREA_LOGISTICS_ISSUE":
        headline = (
            f"Same {cat_words} complaint repeated {same_cnt} time(s) in this customer's history AND "
            f"{peer_cnt} neighbors in {pattern.area} reported the same drop issue — raised to Operations."
        )
        next_step = f"Operations Manager: check morning rider dispatch on {pattern.route_id or pattern.area} and approve disruption credits."
        routed_label = "Raised to Operations"
        tone = "amber"
    elif pattern.pattern_verdict == "ISOLATED_ACCOUNT_TAMPER_RISK":
        headline = (
            f"Repeated {same_cnt} time(s) in this person's history, but 0 neighbors in {pattern.area} reported any issue — "
            "hold auto-refund and verify delivery photo/drop."
        )
        next_step = "Support Agent: check proof of delivery & rider log before issuing credit."
        routed_label = "Hold & Verify (Agent)"
        tone = "amber"
    elif pattern.pattern_verdict == "POLICY_MISUSE_PACKAGING":
        headline = (
            f"Customer repeated packaging claims {same_cnt} time(s) while 0 neighbors in {pattern.area} reported pouch leaks — "
            "automatic replacement declined per policy."
        )
        next_step = "Already handled politely per packaging policy; review only if customer escalates."
        routed_label = "Declined (Repeat Policy)"
        tone = "neutral"
    elif simulated_remedy and simulated_remedy.get("executed"):
        rem_amt = float(simulated_remedy["amount_inr"])
        if category == "DELAYED_DELIVERY" or delivery_status == "DELAYED":
            headline = (
                f"Verified morning drop delay on {product_label} ({same_cnt} prior similar) — "
                f"issued ₹{rem_amt:.0f} care wallet credit."
            )
        elif category in {"PACKAGING_DAMAGE", "PRODUCT_QUALITY", "WRONG_PRODUCT"}:
            headline = (
                f"Clean account with verified pouch/order evidence for {product_label} — "
                f"issued instant ₹{rem_amt:.0f} demo wallet credit."
            )
        else:
            headline = (
                f"Clean account ({same_cnt} prior similar) and {product_label} morning drop {humanize_delivery_status(delivery_status).lower()} — "
                f"issued instant ₹{rem_amt:.0f} demo wallet credit."
            )
        next_step = f"Resolved automatically ({simulated_remedy['remedy_id']}). No manual agent payout needed."
        routed_label = "Auto-Credited (Demo Wallet)"
        tone = "emerald"
    elif has_missing_photo:
        headline = f"Clean account ({same_cnt} prior similar) — waiting for customer to attach a clear pouch photo."
        next_step = "Support Agent: review pouch photo once attached or request photo if customer hasn't uploaded."
        routed_label = "Needs Photo / Agent Review"
        tone = "amber"
    elif same_cnt >= 1:
        headline = (
            f"Similar {cat_words} complaint repeated {same_cnt} time(s) in this customer's history "
            f"({peer_cnt} neighbor(s) affected in {pattern.area}) — queued for agent review."
        )
        next_step = "Support Agent: review past tickets below and send final response."
        routed_label = "Support Agent Review"
        tone = "sky"
    else:
        headline = f"First-time {cat_words} report on account — queued for Support Agent review."
        next_step = "Support Agent: verify order details and approve reply draft."
        routed_label = "Support Agent Review"
        tone = "sky"

    return {
        "headline": headline,
        "personal_history_note": personal_note,
        "area_pattern_note": area_note,
        "order_delivery_note": order_note,
        "recommended_next_step": next_step,
        "routed_label": routed_label,
        "severity_tone": tone,
        "customer_same_category_count": same_cnt,
        "customer_total_complaints": total_cnt,
        "area_peer_count": peer_cnt,
        "batch_related_cases": pattern.batch_related_cases,
    }
