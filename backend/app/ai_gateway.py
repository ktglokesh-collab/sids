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
_ORDER_REF_RE = re.compile(r"\b(ORD-\d{3,8})\b", re.IGNORECASE)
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
    "missed", "not delivered", "never arrived", "didn't deliver", "did not deliver",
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
        batch_match = _BATCH_REF_RE.search(payload.complaint_text)
        return UnderstandingResult(
            ticket_id=payload.ticket_id,
            language_code=parsed.get("language_code", detect_language(payload.complaint_text)),
            english_translation=parsed.get("english_translation"),
            category=parsed.get("category", "OTHER"),
            urgency=parsed.get("urgency", "MEDIUM"),
            food_safety_cue=bool(parsed.get("food_safety_cue", False)),
            natural_variation_cue=bool(parsed.get("natural_variation_cue", False)),
            extracted_order_ref=order_match.group(1).upper() if order_match else None,
            extracted_batch_ref=batch_match.group(1).upper() if batch_match else None,
            image_observation=parsed.get("image_observation"),
            confidence=float(parsed.get("confidence", 0.75)),
            model_provider="gemini",
            model_version=model,
            prompt_hash=_prompt_hash(),
        )
    except Exception:
        # Safe fallback: never drop a case on model failure (FR-29)
        return analyze_deterministic(payload)
