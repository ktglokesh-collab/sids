"""Sid's Farm Care Policy & SOP Knowledge Base (Concept Demo Grounding Data)."""

from typing import Any, Optional

SIDS_FARM_POLICY_KB: list[dict[str, Any]] = [
    {
        "kb_id": "POL-WALLET-01",
        "title": "Instant Morning Miss & Verified Damage Wallet Credit",
        "categories": ["MISSED_DELIVERY", "SHORT_DELIVERY", "PACKAGING_DAMAGE", "WRONG_PRODUCT"],
        "summary": (
            "For verified direct Sid's Farm orders <= INR 250 on accounts with < 2 prior claims in that "
            "category and no tamper/batch-hold flag: confirmed NOT_DELIVERED drops, short dispatches, or "
            "photo-verified leaking pouches qualify for an instant 100% Sid's Farm Wallet credit (simulated in demo) "
            "plus priority redelivery review."
        ),
        "max_auto_credit_inr": 250.0,
    },
    {
        "kb_id": "POL-PHOTO-01",
        "title": "Photo Proof Requirement for Pouch Leakage & Wrong Item",
        "categories": ["PACKAGING_DAMAGE", "WRONG_PRODUCT", "PRODUCT_QUALITY"],
        "summary": (
            "Leakage, seal damage, wrong SKU, or curdling claims require a clear pouch/seal photograph before "
            "instant replacement or wallet credit can be finalized. All uploaded images automatically strip EXIF metadata."
        ),
    },
    {
        "kb_id": "POL-AREA-02",
        "title": "Localized Route / Society Disruption Priority",
        "categories": ["MISSED_DELIVERY", "DELAYED_DELIVERY", "SHORT_DELIVERY"],
        "summary": (
            "When 2 or more subscribers in the same route or area report missed/delayed morning drops, the case is "
            "flagged as an Area Logistics Issue, routed immediately to Operations Management for rider dispatch recovery, "
            "and prioritized for disruption credit clearance."
        ),
    },
    {
        "kb_id": "POL-SAFETY-01",
        "title": "Zero-Compromise Food Safety & Batch Quarantine",
        "categories": ["FOOD_SAFETY_CONCERN", "PRODUCT_QUALITY"],
        "summary": (
            "Any allegation of foreign objects, insects, chemical odor, illness, or batch spoilage triggers an immediate "
            "L1 Urgent QA Escalation. AI never auto-certifies safety or closes food-safety tickets; a Human QA Reviewer "
            "inspects retention samples and linked batches."
        ),
    },
    {
        "kb_id": "POL-VARIATION-01",
        "title": "Pure Dairy Natural Seasonal Variation",
        "categories": ["PRODUCT_QUALITY"],
        "summary": (
            "Because Sid's Farm A2 Cow Milk, Buffalo Milk, and Ghee contain zero preservatives, thickeners, or induced "
            "hormones, mild seasonal shifts in cream layer thickness, color, or aroma are natural rather than defects."
        ),
    },
    {
        "kb_id": "POL-SUB-01",
        "title": "10:00 PM Subscription Cutoff & 4:00–7:30 AM Drop Window",
        "categories": ["SUBSCRIPTION_ORDER", "OTHER"],
        "summary": (
            "Subscription pauses, resumes, and quantity updates submitted before 10:00 PM IST apply automatically to the "
            "next morning's 4:00–7:30 AM doorstep delivery window."
        ),
    },
    {
        "kb_id": "POL-LAB-01",
        "title": ">10,000 Daily Laboratory Quality Checks",
        "categories": ["PRODUCT_QUALITY", "FOOD_SAFETY_CONCERN", "OTHER"],
        "summary": (
            "Every milk batch undergoes 26+ quality and safety parameters daily (>10,000 tests/day) for antibiotics, "
            "hormones, urea, detergents, and preservatives before dispatch."
        ),
    },
    {
        "kb_id": "POL-PARTNER-01",
        "title": "Quick-Commerce Partner Order Ownership",
        "categories": ["MISSED_DELIVERY", "DELAYED_DELIVERY", "PACKAGING_DAMAGE", "BILLING_PAYMENT"],
        "summary": (
            "Orders placed via third-party quick-commerce apps are refunded/delivered through that partner platform, "
            "while Sid's Farm logs the batch ID internally for product QA traceability."
        ),
    },
    {
        "kb_id": "POL-DELAY-01",
        "title": "Morning Drop Window Delay Care Gesture",
        "categories": ["DELAYED_DELIVERY"],
        "summary": (
            "When a verified direct Sid's Farm drop completes after the promised 7:30 AM window on a clean account, "
            "ResolveIQ issues an immediate proactive care update and ₹25 simulated goodwill wallet credit."
        ),
        "max_auto_credit_inr": 25.0,
    },
]


def select_relevant_kb_clauses(
    category: str,
    pattern_verdict: Optional[str] = None,
    has_missing_photo: bool = False,
) -> list[dict[str, Any]]:
    """Select the top Sid's Farm policy KB clauses applicable to this customer case."""
    selected: list[dict[str, Any]] = []
    seen: set[str] = set()

    def _add(kb_id: str) -> None:
        if kb_id in seen:
            return
        for item in SIDS_FARM_POLICY_KB:
            if item["kb_id"] == kb_id:
                selected.append(item)
                seen.add(kb_id)
                break

    if category == "FOOD_SAFETY_CONCERN" or pattern_verdict == "BATCH_QUALITY_SPIKE":
        _add("POL-SAFETY-01")
        _add("POL-LAB-01")
    if pattern_verdict == "AREA_LOGISTICS_ISSUE":
        _add("POL-AREA-02")
    if has_missing_photo:
        _add("POL-PHOTO-01")

    for item in SIDS_FARM_POLICY_KB:
        if category in item["categories"] and item["kb_id"] not in seen:
            selected.append(item)
            seen.add(item["kb_id"])

    if not selected:
        _add("POL-SUB-01")
    return selected[:4]
