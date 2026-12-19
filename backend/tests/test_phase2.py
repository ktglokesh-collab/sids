"""Phase 2 tests: multilingual understanding, strict boundary, context resolution & abstention."""

from pathlib import Path
from fastapi.testclient import TestClient

from app.ai_gateway import analyze_complaint
from app.main import create_app
from app.models import ClassifierPayload


def test_multilingual_and_safety_cue_classification():
    # Telugu script complaint
    te = analyze_complaint(
        ClassifierPayload(
            ticket_id="T1",
            complaint_text="పాలు వాసన సాధారణంగా లేదు. దయచేసి పరిశీలించండి.",
            has_attachment=True,
        )
    )
    assert te.language_code == "te"
    assert te.category == "PRODUCT_QUALITY"
    assert te.english_translation is not None

    # Hinglish (hi-Latn) packaging leak
    hi_latn = analyze_complaint(
        ClassifierPayload(
            ticket_id="T2",
            complaint_text="Packet leak ho raha hai, milk gir gaya.",
            has_attachment=False,
        )
    )
    assert hi_latn.language_code == "hi-Latn"
    assert hi_latn.category == "PACKAGING_DAMAGE"

    # Tenglish (te-Latn) curdled milk
    te_latn = analyze_complaint(
        ClassifierPayload(
            ticket_id="T3",
            complaint_text="Bro paalu pagilindi, vasana vastundi.",
            has_attachment=False,
        )
    )
    assert te_latn.language_code == "te-Latn"
    assert te_latn.category == "PRODUCT_QUALITY"

    # Food safety cue must trigger CRITICAL / FOOD_SAFETY_CONCERN
    safety = analyze_complaint(
        ClassifierPayload(
            ticket_id="T4",
            complaint_text="Found a plastic piece inside paneer pack, child had vomiting.",
            has_attachment=True,
        )
    )
    assert safety.food_safety_cue is True
    assert safety.category == "FOOD_SAFETY_CONCERN"
    assert safety.urgency == "CRITICAL"


def test_phase2_analyze_verified_and_abstention(tmp_path: Path):
    db_file = tmp_path / "test_phase2.db"
    app = create_app(db_path=db_file)
    with TestClient(app) as client:
        # Verified exact match on CASE-00002 (ORD-00002)
        res = client.post("/api/v1/cases/CASE-00002/analyze", headers={"X-Role": "agent"})
        assert res.status_code == 200
        body = res.json()
        assert body["understanding"]["language_code"] == "te"
        assert body["context"]["match_status"] == "VERIFIED"
        assert body["context"]["order_id"] == "ORD-00002"
        assert body["context"]["batch_id"] == "BAT-0055"
        assert body["context"]["channel_ownership"] == "DIRECT_SIDS_FARM"

        # Ingest a ticket with NO order ref and verify abstention (never guesses order/batch)
        client.post(
            "/api/v1/ingest",
            headers={"X-Role": "agent"},
            json={
                "ticket_id": "TKT-NO-REF-1",
                "case_id": "CASE-NO-REF-1",
                "channel": "quick_commerce",
                "city": "Hyderabad",
                "complaint_text": "Milk pouch leaked on arrival",
                "created_at_ist": "2026-12-01T07:10:00+05:30",
            },
        )
        abstain = client.post(
            "/api/v1/cases/CASE-NO-REF-1/analyze",
            headers={"X-Role": "agent"},
        )
        assert abstain.status_code == 200
        ab_body = abstain.json()
        assert ab_body["context"]["match_status"] == "MISSING_CONTEXT"
        assert ab_body["context"]["order_id"] is None
        assert ab_body["context"]["batch_id"] is None
        assert ab_body["context"]["channel_ownership"] == "PARTNER_FULFILLED_QUICK_COMMERCE"
