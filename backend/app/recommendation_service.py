"""Explainable Recommendation Service & Language-Matched Response Copilot."""

from pydantic import BaseModel

from .ai_gateway import UnderstandingResult
from .context_resolver import ContextResolution
from .policy_engine import PolicyEvaluation


class RecommendationBundle(BaseModel):
    case_id: str
    ticket_id: str
    understanding: UnderstandingResult
    context: ContextResolution
    policy: PolicyEvaluation
    draft_reply: str
    draft_language: str
    explainability_summary: str


def generate_draft_reply(
    understanding: UnderstandingResult,
    context: ContextResolution,
    policy: PolicyEvaluation,
) -> str:
    """Generate a customer-safe, editable, language-matched reply draft."""
    lang = understanding.language_code
    order_ref = context.order_id or "your recent order"
    rec = policy.recommendation

    if rec == "URGENT_QA_ESCALATION":
        if lang in {"te", "te-en"}:
            return (
                f"నమస్కారం, {order_ref} పై మీ ఫిర్యాదును మా క్వాలిటీ అస్యూరెన్స్ (QA) బృందానికి "
                "తక్షణ పరిశీలన కోసం పంపాము. త్వరలోనే మీకు అప్‌డేట్ అందిస్తాము."
            )
        if lang == "te-Latn":
            return (
                f"Namaskaram, {order_ref} meeda mee complaint ni urgent ga maa Quality Assurance (QA) team ki "
                "forward chesamu. Verification tarvata meeku update isthamu."
            )
        if lang == "hi":
            return (
                f"नमस्ते, {order_ref} से जुड़ी आपकी शिकायत को हमने तुरंत जांच के लिए क्वालिटी एश्योरेंस (QA) टीम को भेजा है। "
                "सत्यापन के बाद हम आपको जल्द अपडेट देंगे।"
            )
        if lang == "hi-Latn":
            return (
                f"Namaste, {order_ref} se judi aapki complaint ko humne urgent verification ke liye QA team ko "
                "escalate kiya hai. Check karne ke baad aapko jaldi update denge."
            )
        return (
            f"Hello, we have escalated your concern regarding {order_ref} to our Quality Assurance team "
            "for priority verification. We will share an update once the review is complete."
        )

    if rec == "ABSTAIN_MANUAL_CONTEXT_VERIFICATION":
        if lang in {"hi", "hi-Latn"}:
            return (
                "Namaste, aapki complaint verify karne ke liye kripya apna Order ID ya delivery date share karein "
                "taaki hum sahi record check kar sakein."
            )
        if lang in {"te", "te-Latn", "te-en"}:
            return (
                "Namaskaram, mee complaint ni verify cheyadaniki dayachesi mee Order ID leda delivery date share cheyandi."
            )
        return (
            "Hello, to verify your request accurately, please share your Order ID or delivery date "
            "so our support team can review the exact order record."
        )

    if rec == "EXPLAIN_NATURAL_VARIATION_NO_AUTO_REFUND":
        return (
            f"Hello, thank you for reaching out about {order_ref}. Because Sid's Farm dairy products are fresh and "
            "minimally processed, mild seasonal variations in taste or creaminess can occur naturally. "
            "If you notice spoilage or sourness, please share a photo so our QA team can review it."
        )

    if rec == "ROUTE_TO_QUICK_COMMERCE_PARTNER_WITH_BATCH_LOG":
        return (
            f"Hello, since {order_ref} was fulfilled through our quick-commerce partner, please raise the delivery/refund "
            "request in the partner app for fastest resolution. We have also logged the batch details for our internal QA tracking."
        )

    if lang in {"te", "te-en"}:
        return (
            f"నమస్కారం, {order_ref} పై మీ అభ్యర్థన ({rec.replace('_', ' ').lower()}) సమీక్షలో ఉంది. "
            "మా బృందం పరిశీలించి త్వరలోనే మీకు సమాచారం అందిస్తుంది."
        )
    if lang == "te-Latn":
        return (
            f"Namaskaram, {order_ref} paina mee request review lo undi. Maa support team verify chesi "
            "twaralone meeku update isthundi."
        )
    if lang == "hi":
        return (
            f"नमस्ते, {order_ref} से जुड़ा आपका अनुरोध समीक्षा के अधीन है। "
            "हमारी टीम जांच करके आपको जल्द ही अपडेट देगी।"
        )
    if lang == "hi-Latn":
        return (
            f"Namaste, {order_ref} se judi aapki request review mein hai. "
            "Hamari team verify karke aapko jaldi update degi."
        )

    return (
        f"Hello, thank you for contacting Sid's Farm support regarding {order_ref}. "
        f"Your case is under review ({rec.replace('_', ' ').lower()}), and our team will confirm the next step shortly."
    )


def build_recommendation(
    case_id: str,
    understanding: UnderstandingResult,
    context: ContextResolution,
    policy: PolicyEvaluation,
) -> RecommendationBundle:
    draft = generate_draft_reply(understanding, context, policy)
    summary = (
        f"Category={understanding.category} ({understanding.language_code}, conf={understanding.confidence:.2f}) | "
        f"Context={context.match_status} ({context.channel_ownership}) | "
        f"Policy={policy.policy_id}@{policy.policy_version} -> {policy.recommendation} "
        f"(Approver: {policy.required_approver}, Autonomy: {policy.autonomy_level})"
    )
    return RecommendationBundle(
        case_id=case_id,
        ticket_id=understanding.ticket_id,
        understanding=understanding,
        context=context,
        policy=policy,
        draft_reply=draft,
        draft_language=understanding.language_code,
        explainability_summary=summary,
    )
