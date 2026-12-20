"""Provider-neutral AI Gateway for Phase 2 (Complaint Understanding).

Enforces strict data minimisation: accepts only ClassifierPayload
(ticket_id, complaint_text, has_attachment) and optional image bytes.
Never receives customer_id, order_id, batch_id, or gold labels.
"""

import base64
import hashlib
import json
import os
import re
from typing import Optional

import httpx
from pydantic import BaseModel, Field

from .models import ClassifierPayload


class UnderstandingResult(BaseModel):
    ticket_id: str
    language_code: str
    english_translation: Optional[str] = None
    category: str
    urgency: str
    urgency_tier: str = "P2"
    food_safety_cue: bool = False
    natural_variation_cue: bool = False
    extracted_order_ref: Optional[str] = None
    extracted_batch_ref: Optional[str] = None
    image_observation: Optional[str] = None
    confidence: float = Field(ge=0.0, le=1.0)
    model_provider: str
    model_version: str
    prompt_hash: str
    # v3 structured extraction fields
    language_segments: list[str] = Field(default_factory=list)
    summary_original_language: str = ""
    customer_claims: list[str] = Field(default_factory=list)
    requested_resolution: Optional[str] = None
    product_mentions: list[str] = Field(default_factory=list)
    order_identifier_candidates: list[str] = Field(default_factory=list)
    delivery_time_candidates: list[str] = Field(default_factory=list)
    evidence_available: list[str] = Field(default_factory=list)
    evidence_missing: list[str] = Field(default_factory=list)
    safety_cues: list[str] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)
    field_confidences: dict[str, float] = Field(default_factory=dict)
    needs_human_review: bool = True
    reason_codes: list[str] = Field(default_factory=list)


_TELUGU_RE = re.compile(r"[\u0C00-\u0C7F]")
_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_ORDER_REF_RE = re.compile(r"\b(ORD-[A-Z0-9-]{3,20})\b", re.IGNORECASE)
_ORDER_NUM_RE = re.compile(r"\border\s*(?:#|no\.?|id)?\s*[:\-]?\s*(\d{4,8})\b", re.IGNORECASE)
_BATCH_REF_RE = re.compile(r"\b(BAT-[A-Z0-9-]{3,20})\b", re.IGNORECASE)
_TIME_REF_RE = re.compile(r"\b(\d{1,2}(?::\d{2})?\s*(?:am|pm)|morning|evening|today|yesterday|aaj|ivala|ninna)\b", re.IGNORECASE)

_PRODUCT_KEYWORDS = {
    "cow milk": "Cow Milk",
    "buffalo milk": "Buffalo Milk",
    "a2 milk": "A2 Cow Milk",
    "skim milk": "Skim Milk",
    "curd": "Curd",
    "perugu": "Curd",
    "dahi": "Curd",
    "ghee": "Ghee",
    "neyyi": "Ghee",
    "paneer": "Paneer",
    "butter": "Butter",
    "milk": "Milk",
    "paalu": "Milk",
    "palu": "Milk",
    "doodh": "Milk",
    "dudh": "Milk",
}

_TE_LATN_MARKERS = {
    "paalu", "palu", "pagilindi", "chedu", "vasana", "pouch", "raledu",
    "ledu", "oka", "thakkuva", "vachindi", "kunda", "dabba", "perugu",
    "neyyi", "anna", "bro", "andi", "cheyandi", "pampandi", "ayindi", "lo",
    "raaledu", "virigindi", "chirigindi",
}
_HI_LATN_MARKERS = {
    "doodh", "dudh", "phat", "kharab", "nahi", "aaya", "gaya", "raha",
    "hai", "ho", "kam", "bhejo", "karo", "bhai", "packet", "leaking",
    "badbu", "khatta", "paneer", "ghee", "dahi", "aaj", "phir", "mile",
}

_FOOD_SAFETY_TERMS = {
    "worm", "insect", "plastic", "glass", "metal", "foreign", "sick",
    "vomit", "vomiting", "hospital", "poison", "contaminated", "contamination",
    "safety concern", "adulterated", "fungus", "mold", "mould", "chemical",
    "detergent", "unsafe",
    "పురుగు", "విషం", "కల్తీ", "కలుషిత", "వాంతులు", "సురక్షిత",
    "कीड़ा", "जहर", "मिलावट", "उल्टी", "संदूषित",
}
_QUALITY_TERMS = {
    "sour", "curdled", "spoiled", "spoil", "smell", "odor", "odour", "rotten",
    "bad taste", "unusual", "stale", "pagilindi", "vasana", "chedu", "phat",
    "khatta", "badbu", "kharab", "వాసన", "పాడైంది", "విరిగింది", "రుచి",
    "गंध", "खट्टा", "फट", "खराब", "बदबू",
}
_PACKAGING_TERMS = {
    "leak", "leaking", "torn", "broken", "damaged", "punctured", "seal",
    "spilled", "burst", "gir gaya", "cut", "చిరిగింది", "లీక్", "फटा", "लीक",
}
_SHORT_TERMS = {
    "short", "missing", "less quantity", "only 1", "only one", "only two",
    "received only", "matrame", "do hi mile", "kam mile", "half",
    "ek kam", "thakkuva", "తక్కువ", "మాత్రమే", "कम", "गायब", "ही मिले",
}
_MISSED_TERMS = {
    "missed", "not delivered", "never arrived", "did not arrive", "didn't arrive",
    "not arrived", "didn't deliver", "did not deliver", "never delivered",
    "no delivery", "nahi aaya", "nahi aayi", "raaledu", "raledu",
    "రాలేదు", "डिलीवरी नहीं", "नहीं आया", "नहीं आई",
}
_DELAYED_TERMS = {
    "late", "delayed", "delay", "after 8", "after 9", "morning late", "der se",
    "ఆలస్యం", "देर",
}
_WRONG_TERMS = {
    "wrong", "different", "ordered cow", "ordered buffalo", "instead of",
    "galat", "vere", "వేరే", "गलत",
}
_BILLING_TERMS = {
    "charged twice", "double charge", "billing", "invoice", "deducted",
    "wallet", "payment", "refund pending", "paisa", "డబ్బులు", "पैसे",
}
_SUBSCRIPTION_TERMS = {
    "subscription", "pause", "resume", "schedule", "alternate day",
    "vacation", "auto-renew", "plan",
}
_NATURAL_VARIATION_TERMS = {
    "slightly thinner", "less creamy", "lighter color", "mild taste difference",
    "consistency slightly", "malai kam",
}

_SYSTEM_PROMPT = (
    "You are ResolveIQ's complaint understanding module for Sid's Farm dairy support. "
    "Classify the complaint into one of: FOOD_SAFETY_CONCERN, PRODUCT_QUALITY, "
    "PACKAGING_DAMAGE, SHORT_DELIVERY, MISSED_DELIVERY, DELAYED_DELIVERY, "
    "WRONG_PRODUCT, BILLING_PAYMENT, SUBSCRIPTION_ORDER, OTHER. "
    "Never certify a product as safe or unsafe; only report observations. "
    "Return strict JSON with keys: language_code, english_translation, category, "
    "urgency (CRITICAL|HIGH|MEDIUM|LOW), food_safety_cue (bool), "
    "natural_variation_cue (bool), image_observation (string|null), confidence (0..1)."
)


def _prompt_hash() -> str:
    return hashlib.sha256(_SYSTEM_PROMPT.encode("utf-8")).hexdigest()[:12]


def detect_language(text: str) -> str:
    has_te = bool(_TELUGU_RE.search(text))
    has_hi = bool(_DEVANAGARI_RE.search(text))
    tokens = set(re.findall(r"[a-zA-Z]+", text.lower()))
    has_en_words = len(tokens - _TE_LATN_MARKERS - _HI_LATN_MARKERS) > 0

    if has_te and has_en_words:
        return "te-en"
    if has_te:
        return "te"
    if has_hi:
        return "hi"
    if tokens & _TE_LATN_MARKERS:
        return "te-Latn"
    if tokens & _HI_LATN_MARKERS:
        return "hi-Latn"
    if tokens:
        return "en"
    return "unknown"


def _contains_any(text_lower: str, terms: set[str]) -> bool:
    return any(term in text_lower for term in terms)


def analyze_deterministic(payload: ClassifierPayload) -> UnderstandingResult:
    """Fast, offline multilingual & safety-conservative classifier."""
    text = payload.complaint_text or ""
    text_lower = text.lower()
    lang = detect_language(text)

    order_match = _ORDER_REF_RE.search(text)
    order_num_match = _ORDER_NUM_RE.search(text) if not order_match else None
    extracted_order = (
        order_match.group(1).upper()
        if order_match
        else (f"ORD-{order_num_match.group(1)}" if order_num_match else None)
    )
    order_candidates = []
    if order_match:
        order_candidates.append(order_match.group(1).upper())
    if order_num_match:
        order_candidates.append(order_num_match.group(1))
        order_candidates.append(f"ORD-{order_num_match.group(1)}")

    batch_match = _BATCH_REF_RE.search(text)
    time_candidates = [m.group(1) for m in _TIME_REF_RE.finditer(text)]
    product_mentions = sorted({
        prod for kw, prod in _PRODUCT_KEYWORDS.items() if kw in text_lower
    })

    matched_safety_cues = [term for term in _FOOD_SAFETY_TERMS if term in text_lower]
    food_safety = bool(matched_safety_cues)
    natural_var = _contains_any(text_lower, _NATURAL_VARIATION_TERMS) and not food_safety

    if food_safety:
        category, urgency, urgency_tier, conf = "FOOD_SAFETY_CONCERN", "CRITICAL", "P0", 0.92
    elif _contains_any(text_lower, _QUALITY_TERMS):
        category, urgency, urgency_tier, conf = "PRODUCT_QUALITY", "HIGH", "P1", 0.88
    elif _contains_any(text_lower, _PACKAGING_TERMS):
        category, urgency, urgency_tier, conf = "PACKAGING_DAMAGE", "HIGH", "P2", 0.87
    elif _contains_any(text_lower, _SHORT_TERMS):
        category, urgency, urgency_tier, conf = "SHORT_DELIVERY", "MEDIUM", "P2", 0.86
    elif _contains_any(text_lower, _MISSED_TERMS):
        category, urgency, urgency_tier, conf = "MISSED_DELIVERY", "HIGH", "P2", 0.87
    elif _contains_any(text_lower, _DELAYED_TERMS):
        category, urgency, urgency_tier, conf = "DELAYED_DELIVERY", "MEDIUM", "P2", 0.84
    elif _contains_any(text_lower, _WRONG_TERMS):
        category, urgency, urgency_tier, conf = "WRONG_PRODUCT", "MEDIUM", "P2", 0.85
    elif _contains_any(text_lower, _BILLING_TERMS):
        category, urgency, urgency_tier, conf = "BILLING_PAYMENT", "MEDIUM", "P2", 0.85
    elif _contains_any(text_lower, _SUBSCRIPTION_TERMS):
        category, urgency, urgency_tier, conf = "SUBSCRIPTION_ORDER", "LOW", "P3", 0.84
    else:
        category, urgency, urgency_tier, conf = "OTHER", "LOW", "P3", 0.62

    translation = None
    if lang != "en":
        translation = f"[{lang} original preserved; summary: {category.replace('_', ' ').lower()}]"

    img_obs = None
    evidence_available = ["customer_statement"]
    evidence_missing = []
    if payload.has_attachment:
        img_obs = "Attachment descriptor present (synthetic placeholder; no image pixels supplied)."
        evidence_available.append("photo_attachment")
    elif category in {"PRODUCT_QUALITY", "PACKAGING_DAMAGE", "WRONG_PRODUCT", "FOOD_SAFETY_CONCERN"}:
        evidence_missing.append("photo_evidence")

    if not order_candidates:
        evidence_missing.append("order_reference")

    uncertainties = []
    if conf < 0.75:
        uncertainties.append("LOW_CLASSIFICATION_CONFIDENCE")
    if lang == "unknown":
        uncertainties.append("UNCERTAIN_LANGUAGE_SCRIPT")
    if not product_mentions:
        uncertainties.append("PRODUCT_NOT_EXPLICITLY_NAMED")

    reason_codes = [f"LANG_{lang.upper()}", f"CAT_{category}"]
    if food_safety:
        reason_codes.append("SAFETY_CUE_DETECTED")

    return UnderstandingResult(
        ticket_id=payload.ticket_id,
        language_code=lang,
        english_translation=translation,
        category=category,
        urgency=urgency,
        urgency_tier=urgency_tier,
        food_safety_cue=food_safety,
        natural_variation_cue=natural_var,
        extracted_order_ref=extracted_order,
        extracted_batch_ref=batch_match.group(1).upper() if batch_match else None,
        image_observation=img_obs,
        confidence=conf,
        model_provider="local_deterministic_v1",
        model_version="1.1.0",
        prompt_hash=_prompt_hash(),
        language_segments=[lang],
        summary_original_language=text[:240],
        customer_claims=[text[:240]] if text else [],
        requested_resolution="replacement_or_refund_review" if category != "SUBSCRIPTION_ORDER" else "schedule_change",
        product_mentions=product_mentions,
        order_identifier_candidates=order_candidates,
        delivery_time_candidates=time_candidates,
        evidence_available=evidence_available,
        evidence_missing=evidence_missing,
        safety_cues=matched_safety_cues,
        uncertainties=uncertainties,
        field_confidences={
            "category": conf,
            "language": 0.9 if lang != "unknown" else 0.4,
            "order_ref": 0.95 if extracted_order else 0.0,
        },
        needs_human_review=True,
        reason_codes=reason_codes,
    )


def analyze_complaint(
    payload: ClassifierPayload,
    image_bytes: Optional[bytes] = None,
    image_mime: str = "image/jpeg",
    api_key_override: Optional[str] = None,
) -> UnderstandingResult:
    """Analyze complaint via Gemini API if key is set, else deterministic fallback."""
    api_key = api_key_override or os.getenv("GEMINI_API_KEY")
    if not api_key:
        result = analyze_deterministic(payload)
        if image_bytes:
            result.image_observation = (
                "Image uploaded (offline mode): visual inspection pending; not a QA determination."
            )
        return result

    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    parts: list[dict] = [
        {"text": f"{_SYSTEM_PROMPT}\n\nComplaint text:\n{payload.complaint_text}"}
    ]
    if image_bytes:
        parts.append(
            {
                "inline_data": {
                    "mime_type": image_mime,
                    "data": base64.b64encode(image_bytes).decode("ascii"),
                }
            }
        )

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    try:
        resp = httpx.post(
            url,
            json={
                "contents": [{"parts": parts}],
                "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1},
            },
            timeout=15.0,
        )
        resp.raise_for_status()
        raw_text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(raw_text)
        order_match = _ORDER_REF_RE.search(payload.complaint_text)
        order_num = _ORDER_NUM_RE.search(payload.complaint_text)
        extracted_order = (
            order_match.group(1).upper()
            if order_match
            else (f"ORD-{order_num.group(1)}" if order_num else None)
        )
        batch_match = _BATCH_REF_RE.search(payload.complaint_text)
        urgency = parsed.get("urgency", "MEDIUM")
        food_safety = bool(parsed.get("food_safety_cue", False))
        urg_tier = "P0" if food_safety or urgency == "CRITICAL" else ("P1" if urgency == "HIGH" else ("P2" if urgency == "MEDIUM" else "P3"))
        return UnderstandingResult(
            ticket_id=payload.ticket_id,
            language_code=parsed.get("language_code", detect_language(payload.complaint_text)),
            english_translation=parsed.get("english_translation"),
            category=parsed.get("category", "OTHER"),
            urgency=urgency,
            urgency_tier=urg_tier,
            food_safety_cue=food_safety,
            natural_variation_cue=bool(parsed.get("natural_variation_cue", False)),
            extracted_order_ref=extracted_order,
            extracted_batch_ref=batch_match.group(1).upper() if batch_match else None,
            image_observation=parsed.get("image_observation"),
            confidence=float(parsed.get("confidence", 0.75)),
            model_provider="gemini",
            model_version=model,
            prompt_hash=_prompt_hash(),
            summary_original_language=payload.complaint_text[:240],
            customer_claims=[payload.complaint_text[:240]] if payload.complaint_text else [],
            needs_human_review=True,
        )
    except Exception:
        # Safe fallback: never drop a case on model failure (FR-29)
        return analyze_deterministic(payload)


def _deterministic_concierge_reply(
    *,
    case_id: str,
    understanding: UnderstandingResult,
    order_summary: dict,
    prior_total: int,
    same_cat_prior: int,
    peer_count: int,
    area: str,
    pattern_verdict: str,
    escalation_target: str,
    policy_id: str,
    policy_clause: str,
    simulated_remedy: Optional[dict] = None,
    has_missing_photo: bool = False,
    natural_variation_cue: bool = False,
    recommended_bot_reply: Optional[str] = None,
) -> str:
    """Grounded, empathetic response when offline or when deterministic misuse phrasing is required."""
    if pattern_verdict == "POLICY_MISUSE_PACKAGING" and recommended_bot_reply:
        return recommended_bot_reply

    lang = understanding.language_code
    oid = order_summary.get("order_id") or "your recent order"
    prod = order_summary.get("product_name") or order_summary.get("product_id") or "dairy items"
    d_stat = order_summary.get("delivery_status") or "RECORDED"
    amt = order_summary.get("amount_inr") or 0.0

    if simulated_remedy and simulated_remedy.get("executed"):
        rem_amt = float(simulated_remedy["amount_inr"])
        rem_id = simulated_remedy["remedy_id"]
        if lang in {"hi", "hi-Latn"}:
            return (
                f"Namaste! Maine aapka order {oid} ({prod}, status: {d_stat}) aur aapki account history ({prior_total} purane tickets) check ki. "
                f"Sid's Farm Care Policy {simulated_remedy['policy_clause']} ke tahat ₹{rem_amt:.0f} ka instant Simulated Wallet Credit "
                f"(Ref: {rem_id}) aapke account mein credit kar diya gaya hai (Case {case_id})."
            )
        if lang in {"te", "te-en", "te-Latn"}:
            return (
                f"Namaskaram! Mee order {oid} ({prod}, status: {d_stat}) mariyu account history ({prior_total} prior tickets) check chesamu. "
                f"Sid's Farm Policy {simulated_remedy['policy_clause']} prakaram ₹{rem_amt:.0f} Simulated Wallet Credit (Ref: {rem_id}) "
                f"ventane mee wallet ki credit chesamu (Case {case_id})."
            )
        return (
            f"I checked your order {oid} ({prod}, delivery status: {d_stat}) and verified your account history ({prior_total} prior tickets). "
            f"Under Sid's Farm Care Policy {simulated_remedy['policy_clause']}, I've issued an instant Simulated Wallet Credit of ₹{rem_amt:.0f} "
            f"(Ref: {rem_id}) and logged {case_id} as resolved so you aren't out of pocket."
        )

    if understanding.food_safety_cue or pattern_verdict == "BATCH_QUALITY_SPIKE":
        if lang in {"hi", "hi-Latn"}:
            return (
                f"Namaste — humne turant aapka order {oid} ({prod}, Batch {order_summary.get('batch_id') or 'tracked'}) check kiya hai. "
                f"Food-safety Policy D-001 (POL-SAFETY-01) ke tahat {case_id} ko urgent L1 QA review ke liye bheja gaya hai; "
                "kripya packet alag rakhein — humari QA team batch aur sample inspect karke aapse jaldi sampark karegi."
            )
        if lang in {"te", "te-en", "te-Latn"}:
            return (
                f"Namaskaram — mee order {oid} ({prod}, Batch {order_summary.get('batch_id') or 'tracked'}) mariyu batch records ventane check chesamu. "
                f"Policy D-001 (POL-SAFETY-01) prakaram {case_id} ni Urgent QA Review ki escalate chesamu. Dayachesi aa packet ni pakkana unchandi; "
                "maa QA specialist batch check chesi meeku ventane update istharu."
            )
        return (
            f"I've immediately verified {oid} ({prod}, Batch {order_summary.get('batch_id') or 'N/A'}) and escalated {case_id} for Urgent L1 QA Review under Policy D-001 (POL-SAFETY-01). "
            "Please keep the pouch refrigerated/aside if possible — our Quality Assurance specialist is reviewing the batch logs and will reach out shortly."
        )

    if pattern_verdict == "AREA_LOGISTICS_ISSUE":
        if lang in {"hi", "hi-Latn"}:
            return (
                f"Namaste! Maine aapka order {oid} ({prod}, status: {d_stat}) aur purane tickets ({prior_total} total, {same_cat_prior} missed drops) check kiye. "
                f"{area} ({order_summary.get('route_id') or 'aapke route'}) par {peer_count} aur neighbors ne bhi yahi delivery issue report kiya hai — "
                f"Policy {policy_id} (POL-AREA-02) ke tahat {case_id} ko priority Ops recovery & disruption credit review ke liye Operations Manager ko assign kar diya gaya hai."
            )
        if lang in {"te", "te-en", "te-Latn"}:
            return (
                f"Namaskaram! Mee order {oid} ({prod}, status: {d_stat}) mariyu account history ({prior_total} prior cases) check chesamu. "
                f"{area} route lo inko {peer_count} customers kuda ide delivery problem report chesaru. "
                f"Policy {policy_id} (POL-AREA-02) prakaram {case_id} ni priority route recovery & credit review kosam Ops Manager ki escalate chesamu."
            )
        return (
            f"I checked {oid} ({prod}, delivery status: {d_stat}) along with your account history ({prior_total} prior cases) and route logs for {area}. "
            f"Because {peer_count} nearby subscribers on route {order_summary.get('route_id') or area} reported the same disruption, "
            f"Policy {policy_id} (POL-AREA-02) routed {case_id} directly to Operations Management for priority route recovery and credit clearance."
        )

    if has_missing_photo:
        return (
            f"I pulled your order {oid} ({prod}, ₹{amt:.0f}, status: {d_stat}) and checked Policy {policy_id} (POL-PHOTO-01). "
            f"Everything on your clean account looks eligible, so please upload a quick photo of the pouch/seal using the camera button below — "
            f"once attached, I can immediately trigger verification or a simulated wallet credit on {case_id}."
        )

    if natural_variation_cue:
        return (
            f"I checked {oid} ({prod}, Batch {order_summary.get('batch_id') or 'tracked'}, QA: {order_summary.get('batch_qa_status') or 'RELEASED'}) against Policy POL-VARIATION-01. "
            "Because Sid's Farm milk uses zero thickeners or preservatives, mild seasonal shifts in cream thickness or color can occur naturally. "
            f"If the milk tastes sour or has curdled, please attach a photo on {case_id} so our QA team can assist immediately."
        )

    if understanding.category == "SUBSCRIPTION_ORDER" and recommended_bot_reply:
        return (
            f"I checked your account and latest order {oid} ({prod}, scheduled {order_summary.get('scheduled_delivery_date') or 'next cycle'}) under Policy POL-SUB-01. "
            + recommended_bot_reply
        )

    return (
        f"I checked order {oid} ({prod}, ₹{amt:.0f}, delivery status: {d_stat}) along with your {prior_total} prior ticket(s) against Policy {policy_id} ({policy_clause}). "
        f"I've logged {case_id} and queued it with {escalation_target.replace('_', ' ').title()} with full order and batch traceability attached."
    )


def generate_concierge_response(
    *,
    case_id: str,
    complaint_text: str,
    understanding: UnderstandingResult,
    order_summary: dict,
    prior_total: int,
    same_cat_prior: int,
    prior_snippets: list[str],
    peer_count: int,
    area: str,
    pattern_verdict: str,
    escalation_target: str,
    policy_id: str,
    policy_clause: str,
    kb_clauses: list[dict],
    simulated_remedy: Optional[dict] = None,
    has_missing_photo: bool = False,
    natural_variation_cue: bool = False,
    recommended_bot_reply: Optional[str] = None,
    api_key_override: Optional[str] = None,
) -> tuple[str, str]:
    """Generate a helpful, policy-grounded response via Gemini LLM if configured, else rich local synthesis."""
    fallback = _deterministic_concierge_reply(
        case_id=case_id,
        understanding=understanding,
        order_summary=order_summary,
        prior_total=prior_total,
        same_cat_prior=same_cat_prior,
        peer_count=peer_count,
        area=area,
        pattern_verdict=pattern_verdict,
        escalation_target=escalation_target,
        policy_id=policy_id,
        policy_clause=policy_clause,
        simulated_remedy=simulated_remedy,
        has_missing_photo=has_missing_photo,
        natural_variation_cue=natural_variation_cue,
        recommended_bot_reply=recommended_bot_reply,
    )

    # Preserve exact deterministic compliance phrasing on misuse declines
    if pattern_verdict == "POLICY_MISUSE_PACKAGING":
        return fallback, "local_policy_concierge"

    api_key = api_key_override or os.getenv("GEMINI_API_KEY")
    if not api_key:
        return fallback, "local_policy_concierge"

    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    kb_text = "\n".join(f"- {c['kb_id']} ({c['title']}): {c['summary']}" for c in kb_clauses)
    concierge_context = {
        "case_id": case_id,
        "detected_language": understanding.language_code,
        "category": understanding.category,
        "customer_message": complaint_text,
        "checked_current_order": order_summary,
        "checked_older_ticket_history": {
            "total_prior_cases": prior_total,
            "same_category_prior_cases": same_cat_prior,
            "recent_tickets": prior_snippets[:3],
            "area": area,
            "nearby_peer_same_issue_count": peer_count,
        },
        "matched_policy_rule": {"policy_id": policy_id, "clause": policy_clause},
        "pattern_verdict": pattern_verdict,
        "escalation_target": escalation_target,
        "missing_photo_required": has_missing_photo,
        "simulated_remedy_executed": simulated_remedy,
    }
    sys_prompt = (
        "You are Sid's Farm ResolveIQ Care Concierge — warm, specific, trustworthy, and genuinely helpful.\n"
        "You have JUST queried the live customer database, order/delivery system, prior ticket history, and Sid's Farm policies below.\n"
        "Sid's Farm Policies:\n"
        f"{kb_text}\n\n"
        "Instructions:\n"
        "1. Reply in the EXACT same language/script as `detected_language` (English, Hindi/Devanagari, Hinglish `hi-Latn`, Telugu, or Roman Telugu `te-Latn`/`te-en`).\n"
        "2. Directly address the customer's question and show what you actually checked: quote their real order ID, item, delivery status, and relevant ticket/area findings naturally.\n"
        "3. Follow the grounded facts strictly:\n"
        "   - If `simulated_remedy_executed.executed` is true: warmly confirm the exact Simulated Wallet Credit amount in INR and reference ID (`remedy_id`) under the policy.\n"
        "   - If `missing_photo_required` is true: ask kindly for a quick pouch photo in chat to unlock instant verification/wallet credit.\n"
        "   - If `escalation_target` is OPS_MANAGER or QA_REVIEWER: clearly explain why (area disruption across neighbors OR food-safety/batch QA policy) and what happens next, citing `case_id`.\n"
        "   - NEVER invent credits, refunds, or medical safety guarantees not present in the facts.\n"
        "4. Write 3-4 concise, natural sentences without robot boilerplate or markdown headers."
    )

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    try:
        resp = httpx.post(
            url,
            json={
                "contents": [
                    {
                        "parts": [
                            {
                                "text": f"{sys_prompt}\n\nVerified Case & Order Context:\n{json.dumps(concierge_context, ensure_ascii=False)}"
                            }
                        ]
                    }
                ],
                "generationConfig": {"temperature": 0.25, "maxOutputTokens": 320},
            },
            timeout=15.0,
        )
        resp.raise_for_status()
        text = (
            resp.json()
            .get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "")
            .strip()
        )
        if text:
            return text, f"gemini:{model}"
    except Exception:
        pass
    return fallback, "local_policy_concierge"
