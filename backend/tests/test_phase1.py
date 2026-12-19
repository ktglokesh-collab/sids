"""Phase 1 tests: foundation data plane, idempotency, repeat-contact linkage, and RBAC."""

from pathlib import Path
from fastapi.testclient import TestClient

from app.main import create_app


def test_phase1_seed_and_idempotency(tmp_path: Path):
    db_file = tmp_path / "test_resolveiq.db"
    app = create_app(db_path=db_file)
    with TestClient(app) as client:
        res = client.get("/api/v1/health")
        assert res.status_code == 200
        body = res.json()
        assert body["cases"] >= 360
        assert body["interactions"] >= 400
        assert body["synthetic_data_only"] is True

        # Idempotent replay of an existing ticket should not create a duplicate
        replay = client.post(
            "/api/v1/ingest",
            headers={"X-Role": "agent"},
            json={
                "ticket_id": "TKT-00002",
                "case_id": "CASE-00002",
                "complaint_text": "Duplicate replay",
                "created_at_ist": "2026-11-09T03:19:00+05:30",
            },
        )
        assert replay.status_code == 200
        assert replay.json()["created"] is False
        assert replay.json()["idempotent_replay"] is True

        # Repeat contact case CASE-00056 has 2 interactions (TKT-00056 and TKT-00363)
        case_detail = client.get(
            "/api/v1/cases/CASE-00056",
            headers={"X-Role": "agent"},
        )
        assert case_detail.status_code == 200
        detail_json = case_detail.json()
        assert detail_json["case"]["interaction_count"] == 2
        assert len(detail_json["interactions"]) == 2
        assert detail_json["interactions"][1]["is_repeat_contact"] is True


def test_phase1_rbac_and_strict_classifier_boundary(tmp_path: Path):
    db_file = tmp_path / "test_rbac.db"
    app = create_app(db_path=db_file)
    with TestClient(app) as client:
        # Customer A can view own case CASE-00002 (owned by CUST-0200)
        own = client.get(
            "/api/v1/cases/CASE-00002",
            headers={"X-Role": "customer", "X-Customer-Id": "CUST-0200"},
        )
        assert own.status_code == 200
        assert own.json()["internal_notes"] is None
        assert own.json()["context_snapshot"] is None

        # Customer B cannot view Customer A's case
        other = client.get(
            "/api/v1/cases/CASE-00002",
            headers={"X-Role": "customer", "X-Customer-Id": "CUST-0303"},
        )
        assert other.status_code == 403

        # Admin cannot routinely access customer cases
        admin_cases = client.get("/api/v1/cases", headers={"X-Role": "admin"})
        assert admin_cases.status_code == 403

        # Classifier payload exposes only ticket_id, complaint_text, has_attachment
        clf = client.get(
            "/api/v1/classifier-payload/TKT-00002",
            headers={"X-Role": "agent"},
        )
        assert clf.status_code == 200
        assert set(clf.json().keys()) == {"ticket_id", "complaint_text", "has_attachment"}

        # Demo policy rules cover all 10 categories
        rules = client.get("/api/v1/policy/rules", headers={"X-Role": "agent"})
        assert rules.status_code == 200
        assert len(rules.json()) == 10
