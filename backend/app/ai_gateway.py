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
import time
from typing import Optional

import httpx
from pydantic import BaseModel, Field

from .models import ClassifierPayload

_ENV_GEMINI_DISABLED_UNTIL: float = 0.0


def _resolve_effective_api_key(api_key_override: Optional[str], use_external_llm: bool) -> Optional[str]:
    if not use_external_llm:
        return None
    if api_key_override:
        return api_key_override
    if time.monotonic() < _ENV_GEMINI_DISABLED_UNTIL:
        return None
    return os.getenv("GEMINI_API_KEY") or None


def _trip_env_gemini_circuit(api_key_override: Optional[str]) -> None:
    global _ENV_GEMINI_DISABLED_UNTIL
    if not api_key_override:
        _ENV_GEMINI_DISABLED_UNTIL = time.monotonic() + 120.0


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
    use_external_llm: bool = True,
) -> UnderstandingResult:
    """Analyze complaint via Gemini API if key is set, else deterministic fallback."""
    api_key = _resolve_effective_api_key(api_key_override, use_external_llm)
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
        _trip_env_gemini_circuit(api_key_override)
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
    prod = order_summary.get("readable_product") or order_summary.get("product_name") or "dairy order"
    d_stat = order_summary.get("readable_delivery_status") or "Checked"
    amt = order_summary.get("amount_inr") or 0.0

    if simulated_remedy and simulated_remedy.get("executed"):
        rem_amt = float(simulated_remedy["amount_inr"])
        rem_id = simulated_remedy["remedy_id"]
        d_raw = str(order_summary.get("delivery_status") or "")
        if understanding.category == "DELAYED_DELIVERY" or d_raw == "DELAYED":
            if lang in {"hi", "hi-Latn"}:
                return (
                    f"Namaste! Maine aapka {prod} order ({oid}) check kiya — subah ki delivery thodi late hui thi. "
                    f"Aapki suvidha ke liye aapke Sid's Farm wallet mein ₹{rem_amt:.0f} care credit add kar diya gaya hai ({rem_id})."
                )
            if lang in {"te", "te-en", "te-Latn"}:
                return (
                    f"Namaskaram! Mee {prod} order ({oid}) check chesamu — ee roju morning delivery konchem late ayyindi. "
                    f"Ventane mee Sid's Farm wallet ki ₹{rem_amt:.0f} care credit vesamu ({rem_id})."
                )
            return (
                f"I checked your {prod} order ({oid}) and confirmed your morning delivery arrived past our usual drop window. "
                f"I've added a ₹{rem_amt:.0f} care credit directly to your Sid's Farm demo wallet ({rem_id})."
            )
        if understanding.category in {"PACKAGING_DAMAGE", "PRODUCT_QUALITY", "WRONG_PRODUCT"}:
            if lang in {"hi", "hi-Latn"}:
                return (
                    f"Namaste! Aapke {prod} order ({oid}) ke packet issue aur photo ko verify kar liya gaya hai. "
                    f"Aapke Sid's Farm wallet mein turant ₹{rem_amt:.0f} credit kar diye gaye hain ({rem_id})."
                )
            if lang in {"te", "te-en", "te-Latn"}:
                return (
                    f"Namaskaram! Mee {prod} order ({oid}) pouch issue mariyu photo proof ni check chesamu. "
                    f"Ventane mee Sid's Farm wallet ki ₹{rem_amt:.0f} credit chesamu ({rem_id})."
                )
            return (
                f"I checked your {prod} order ({oid}) and verified the pouch issue from your details. "
                f"I've added a ₹{rem_amt:.0f} credit straight to your Sid's Farm demo wallet ({rem_id}) right away."
            )
        if lang in {"hi", "hi-Latn"}:
            return (
                f"Namaste! Maine aapka {prod} order ({oid}) check kiya aur dekha ki subah ki delivery poori nahi hui thi. "
                f"Aapke Sid's Farm wallet mein ₹{rem_amt:.0f} turant credit kar diye gaye hain ({rem_id})."
            )
        if lang in {"te", "te-en", "te-Latn"}:
            return (
                f"Namaskaram! Mee {prod} order ({oid}) check chesamu — ee roju morning delivery raledu ani telisindi. "
                f"Ventane mee Sid's Farm wallet ki ₹{rem_amt:.0f} credit chesamu ({rem_id})."
            )
        return (
            f"I checked your {prod} order ({oid}) and confirmed the morning drop wasn't completed. "
            f"I've added a ₹{rem_amt:.0f} credit straight to your Sid's Farm demo wallet ({rem_id}) so you aren't out of pocket."
        )

    if understanding.food_safety_cue or pattern_verdict == "BATCH_QUALITY_SPIKE":
        if lang in {"hi", "hi-Latn"}:
            return (
                f"Namaste — humne turant aapka {prod} order ({oid}) check kiya hai aur isse humari Quality team ko priority par bhej diya hai. "
                "Kripya packet fridge mein alag rakh dein — humari quality specialist team jaldi check karke aapse sampark karegi."
            )
        if lang in {"te", "te-en", "te-Latn"}:
            return (
                f"Namaskaram — mee {prod} order ({oid}) ventane check chesi maa Quality team ki priority ga pampamu. "
                "Dayachesi aa packet ni pakkana unchandi — maa quality specialist meeku twaralone call chestaru."
            )
        return (
            f"I checked your {prod} order ({oid}) right away and escalated this on high priority to our Quality team. "
            "Please keep the pouch aside in the fridge — a quality specialist will inspect this batch and reach out to you shortly."
        )

    if escalation_target == "OPS_MANAGER":
        if lang in {"hi", "hi-Latn"}:
            return (
                f"Namaste! Maine aapka {prod} order ({oid}) check kiya — morning drop abhi {d_stat.lower()} dikh raha hai. "
                "Aapki complaint aur order details humari local delivery operations team ko priority par bhej di gayi hain taaki aapki subah ki delivery jaldi sort ho sake."
            )
        if lang in {"te", "te-en", "te-Latn"}:
            return (
                f"Namaskaram! Mee {prod} order ({oid}) delivery update ({d_stat}) check chesamu. "
                "Ee complaint ni ventane maa local delivery team ki priority ga forward chesamu — vaaru twaralone mee drop ni check chesi update istharu."
            )
        return (
            f"I checked your {prod} order ({oid}) and saw the morning drop status is {d_stat}. "
            "I've sent your order details straight to our delivery operations team on priority so they can sort out your drop and follow up with you soon."
        )

    if has_missing_photo:
        return (
            f"I found your {prod} order ({oid}). "
            "Could you please snap and upload a quick photo of the milk pouch using the camera icon below? "
            "Once you share it, our team can verify and process a replacement or wallet credit right away."
        )

    if natural_variation_cue:
        return (
            f"I checked your {prod} order ({oid}). "
            "Because Sid's Farm milk is completely natural with no thickeners or preservatives, slight seasonal changes in cream thickness or taste can happen naturally. "
            "If the milk ever tastes sour or has curdled, just share a quick photo below and we'll get it replaced immediately."
        )

    if understanding.category == "SUBSCRIPTION_ORDER" and recommended_bot_reply:
        return (
            f"I checked your {prod} subscription and latest order ({oid}). "
            + recommended_bot_reply
        )

    return (
        f"I checked your {prod} order ({oid}, {d_stat}) and shared all the details with our Sid's Farm support team. "
        "A specialist is reviewing this now and will follow up with the right fix for you shortly."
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
    use_external_llm: bool = True,
) -> tuple[str, str]:
    """Generate a helpful, layman-friendly customer response via Gemini LLM or grounded local fallback."""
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

    api_key = _resolve_effective_api_key(api_key_override, use_external_llm)
    if not api_key:
        return fallback, "local_policy_concierge"

    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    kb_text = "\n".join(f"- {c['title']}: {c['summary']}" for c in kb_clauses)
    concierge_context = {
        "detected_language": understanding.language_code,
        "issue_topic": understanding.category.replace("_", " ").lower(),
        "customer_message": complaint_text,
        "order": {
            "order_id": order_summary.get("order_id"),
            "product": order_summary.get("readable_product") or order_summary.get("product_name"),
            "quantity": order_summary.get("quantity"),
            "delivery_status": order_summary.get("readable_delivery_status"),
        },
        "resolution_taken": (
            {
                "wallet_credit_inr": simulated_remedy["amount_inr"],
                "credit_reference": simulated_remedy["remedy_id"],
            }
            if simulated_remedy and simulated_remedy.get("executed")
            else (
                "photo_needed_before_credit"
                if has_missing_photo
                else (
                    "escalated_to_quality_team"
                    if understanding.food_safety_cue or escalation_target == "QA_REVIEWER"
                    else (
                        "sent_to_delivery_ops_team"
                        if escalation_target == "OPS_MANAGER"
                        else "queued_for_support_specialist"
                    )
                )
            )
        ),
    }
    sys_prompt = (
        "You are Sid's Farm Care Helper — warm, everyday, human, and easy for any customer to understand.\n"
        "Helpful policy facts you can use naturally:\n"
        f"{kb_text}\n\n"
        "Strict Rules:\n"
        "1. Speak in plain everyday layman language matching `detected_language` (English, Hindi, Hinglish, Telugu, or Roman Telugu).\n"
        "2. NEVER show developer codes, underscores, internal policy IDs, or SKU tags (no `NOT_DELIVERED`, `MILK_A2_1L`, `POL-WALLET-01`, `D-005`, `AREA_LOGISTICS_ISSUE`, or `QA_REVIEWER`).\n"
        "3. PRIVACY & ROLE BOUNDARY: NEVER tell the customer about other neighbors' complaints, repeat abuse counts, fraud/tampering checks, or internal ticket interpretations — keep those internal!\n"
        "4. Be genuinely helpful in 2-4 warm sentences:\n"
        "   - Mention the product/order and delivery status naturally.\n"
        "   - If `wallet_credit_inr` is set, confirm the exact demo wallet credit amount and reference.\n"
        "   - If `photo_needed_before_credit`, politely invite a pouch photo using the camera button.\n"
        "   - If escalated to quality or delivery ops, reassure clearly what happens next."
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
        _trip_env_gemini_circuit(api_key_override)
    return fallback, "local_policy_concierge"
