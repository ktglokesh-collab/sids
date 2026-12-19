"""Phase 3 tests: deterministic policy engine, explainability, workflow, RBAC, and copilot."""

from pathlib import Path
from fastapi.testclient import TestClient

from app.ai_gateway import UnderstandingResult
from app.context_resolver import ContextResolution
from app.db import get_connection, init_schema, seed_synthetic_data
from app.main import create_app
from app.policy_engine import evaluate_policy


def _verified_ctx(**overrides) -> ContextResolution:
    base = dict(
        ticket_id="TKT-TEST",
        case_id="CASE-TEST",
        match_status="VERIFIED",
        match_method="EXACT_ORDER_REFERENCE",
        match_confidence=1.0,
        channel="sid_app",
        channel_ownership="DIRECT_SIDS_FARM",
        customer_id="CUST-0001",
        order_id="ORD-00001",
        order_date="2026-11-09",
        order_status="FULFILLED",
        city="Hyderabad",
        product_id="MILK_COW_1L",
        product_name="Cow Milk 1L",
        batch_id="BAT-0001",
        batch_qa_status="RELEASED",
        quantity_ordered=2,
        delivery_id="DLV-00001",
        delivery_status="DELIVERED",
        route_id="RTE-HYD-01",
        rider_id="RDR-HYD-01",
        retrieved_at_utc="2026-12-01T00:00:00Z",
    )
    base.update(overrides)
    return ContextResolution(**base)


def _understanding(category: str, **overrides) -> UnderstandingResult:
    base = dict(
        ticket_id="TKT-TEST",
        language_code="en",
        category=category,
        urgency="MEDIUM",
        food_safety_cue=(category == "FOOD_SAFETY_CONCERN"),
        natural_variation_cue=False,
        confidence=0.9,
        model_provider="local_deterministic_v1",
        model_version="1.0.0",
        prompt_hash="test",
    )
    base.update(overrides)
    return UnderstandingResult(**base)


def test_all_10_category_policy_mappings(tmp_path: Path):
    conn = get_connection(tmp_path / "p3_rules.db")
    seed_synthetic_data(conn)
    ctx = _verified_ctx()

    expected = {
        "FOOD_SAFETY_CONCERN": "URGENT_QA_ESCALATION",
        "PRODUCT_QUALITY": "QA_INVESTIGATION",
        "PACKAGING_DAMAGE": "REPLACEMENT_REVIEW",
        "SHORT_DELIVERY": "MISSING_ITEM_REVIEW",
        "MISSED_DELIVERY": "DELIVERY_INVESTIGATION",
        "DELAYED_DELIVERY": "DELIVERY_REVIEW",
        "WRONG_PRODUCT": "CORRECT_ITEM_REVIEW",
        "BILLING_PAYMENT": "PAYMENT_RECONCILIATION",
        "SUBSCRIPTION_ORDER": "SUBSCRIPTION_SUPPORT",
        "OTHER": "REQUEST_INFO_OR_MANUAL_REVIEW",
    }
    for cat, rec in expected.items():
        ev = evaluate_policy(conn, _understanding(cat), ctx, has_attachment=True)
        assert ev.recommendation == rec, f"Failed mapping for {cat}"
        assert ev.policy_id.startswith("D-")
        assert ev.human_review_required is True
    conn.close()


def test_effective_date_natural_variation_qc_and_missing_evidence(tmp_path: Path):
    conn = get_connection(tmp_path / "p3_edge.db")
    seed_synthetic_data(conn)

    # 1. Effective date before 2026-01-01 -> no active policy -> abstain
    old_ctx = _verified_ctx(order_date="2025-12-15")
    old_ev = evaluate_policy(conn, _understanding("PACKAGING_DAMAGE"), old_ctx, has_attachment=True)
    assert old_ev.recommendation == "ABSTAIN_NO_ACTIVE_POLICY_FOR_DATE"

    # 2. Natural variation vs suspected defect
    nat = evaluate_policy(
        conn,
        _understanding("PRODUCT_QUALITY", natural_variation_cue=True),
        _verified_ctx(),
        has_attachment=False,
    )
    assert nat.recommendation == "EXPLAIN_NATURAL_VARIATION_NO_AUTO_REFUND"

    # 3. Quick-commerce partner fulfilment ownership
    qc_ctx = _verified_ctx(channel="quick_commerce", channel_ownership="PARTNER_FULFILLED_QUICK_COMMERCE")
    qc_ev = evaluate_policy(conn, _understanding("SHORT_DELIVERY"), qc_ctx, has_attachment=False)
    assert qc_ev.recommendation == "ROUTE_TO_QUICK_COMMERCE_PARTNER_WITH_BATCH_LOG"

    # 4. Missing photo evidence flagged for PACKAGING_DAMAGE
    no_photo = evaluate_policy(conn, _understanding("PACKAGING_DAMAGE"), _verified_ctx(), has_attachment=False)
    assert "photo_evidence" in no_photo.missing_information

    # 5. Replacement unavailable when batch is UNDER_REVIEW
    under_rev = evaluate_policy(
        conn,
        _understanding("PACKAGING_DAMAGE"),
        _verified_ctx(batch_qa_status="UNDER_REVIEW"),
        has_attachment=True,
    )
    assert under_rev.recommendation == "REPLACEMENT_UNAVAILABLE_ESCALATE_QA_OR_CREDIT_REVIEW"
    assert under_rev.required_approver == "QA_REVIEWER"

    # 6. Missing / ambiguous context abstains
    miss_ctx = _verified_ctx(match_status="MISSING_CONTEXT", order_id=None, batch_id=None)
    miss_ev = evaluate_policy(conn, _understanding("SHORT_DELIVERY"), miss_ctx, has_attachment=False)
    assert miss_ev.recommendation == "ABSTAIN_MANUAL_CONTEXT_VERIFICATION"
    conn.close()


def test_phase3_workflow_rbac_qa_and_duplicate_prevention(tmp_path: Path):
    db_file = tmp_path / "p3_api.db"
    app = create_app(db_path=db_file)
    with TestClient(app) as client:
        # Packaging damage case CASE-00293 (Hinglish: "Packet leak ho raha hai, milk gir gaya.")
        rec = client.post("/api/v1/cases/CASE-00293/recommend", headers={"X-Role": "agent"})
        assert rec.status_code == 200
        rec_json = rec.json()
        assert rec_json["policy"]["recommendation"] == "REPLACEMENT_REVIEW"
        assert rec_json["draft_language"] == "hi-Latn"

        # Unauthorized approval by Customer or Admin must be blocked (403)
        cust_try = client.post(
            "/api/v1/cases/CASE-00293/decide",
            headers={"X-Role": "customer", "X-Customer-Id": "CUST-0240"},
            json={"action": "APPROVE"},
        )
        assert cust_try.status_code == 403
        admin_try = client.post(
            "/api/v1/cases/CASE-00293/decide",
            headers={"X-Role": "admin"},
            json={"action": "APPROVE"},
        )
        assert admin_try.status_code == 403

        # Agent modifies draft reply and approves
        edited = "Namaste, ORD-00293 ke liye replacement review approve ho gaya hai."
        ok = client.post(
            "/api/v1/cases/CASE-00293/decide",
            headers={"X-Role": "agent", "X-Actor-Id": "agent-1"},
            json={"action": "MODIFY", "edited_reply_text": edited, "rationale": "Verified leak"},
        )
        assert ok.status_code == 200
        assert ok.json()["new_status"] == "MODIFIED"
        assert ok.json()["reply_recorded"] is True

        # Duplicate approval must fail (409 Conflict)
        dup = client.post(
            "/api/v1/cases/CASE-00293/decide",
            headers={"X-Role": "agent"},
            json={"action": "APPROVE"},
        )
        assert dup.status_code == 409

        # Customer sees approved reply without internal notes
        cust_view = client.get(
            "/api/v1/cases/CASE-00293",
            headers={"X-Role": "customer", "X-Customer-Id": "CUST-0240"},
        )
        assert cust_view.status_code == 200
        assert cust_view.json()["customer_safe_status"]["message"] == edited
        assert cust_view.json()["internal_notes"] is None

        # Cross-account isolation
        other_cust = client.get(
            "/api/v1/cases/CASE-00293",
            headers={"X-Role": "customer", "X-Customer-Id": "CUST-0200"},
        )
        assert other_cust.status_code == 403

        # QA-only disposition enforcement on CASE-00002 (PRODUCT_QUALITY -> QA_REVIEWER)
        client.post("/api/v1/cases/CASE-00002/recommend", headers={"X-Role": "agent"})
        agent_qa_try = client.post(
            "/api/v1/cases/CASE-00002/decide",
            headers={"X-Role": "agent"},
            json={"action": "APPROVE"},
        )
        assert agent_qa_try.status_code == 403

        # Agent escalates to QA -> appears in /api/v1/ops/escalations -> QA approves
        esc = client.post(
            "/api/v1/cases/CASE-00002/decide",
            headers={"X-Role": "agent"},
            json={"action": "ESCALATE_QA", "rationale": "Suspected quality issue"},
        )
        assert esc.status_code == 200
        assert esc.json()["new_status"] == "ESCALATED"

        ops_q = client.get("/api/v1/ops/escalations", headers={"X-Role": "qa_reviewer"})
        assert ops_q.status_code == 200
        assert any(r["case_id"] == "CASE-00002" for r in ops_q.json())

        qa_ok = client.post(
            "/api/v1/cases/CASE-00002/decide",
            headers={"X-Role": "qa_reviewer", "X-Actor-Id": "qa-lead"},
            json={"action": "APPROVE", "rationale": "QA batch check initiated"},
        )
        assert qa_ok.status_code == 200

        # Audit history recorded
        audit = client.get("/api/v1/audit", headers={"X-Role": "ops_manager"})
        assert audit.status_code == 200
        assert len(audit.json()) >= 4
