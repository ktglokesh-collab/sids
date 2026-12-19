"""Phase 4 tests: exposure-normalized cluster detection, negative control guardrail, and CAPA."""

from pathlib import Path
from fastapi.testclient import TestClient

from app.main import create_app


def test_phase4_planted_signals_and_negative_control(tmp_path: Path):
    db_file = tmp_path / "p4_signals.db"
    app = create_app(db_path=db_file)
    with TestClient(app) as client:
        # Customer and Agent cannot access Ops signals
        assert client.get("/api/v1/ops/signals", headers={"X-Role": "agent"}).status_code == 403
        assert (
            client.get(
                "/api/v1/ops/signals",
                headers={"X-Role": "customer", "X-Customer-Id": "CUST-0200"},
            ).status_code
            == 403
        )

        res = client.get("/api/v1/ops/signals", headers={"X-Role": "ops_manager"})
        assert res.status_code == 200
        signals = res.json()
        by_id = {s["entity_id"]: s for s in signals}

        # All 3 planted signals detected as HIGH / INVESTIGATE with deduplicated unique cases
        for eid in ["BAT-PLANTED-001", "RTE-HYD-PLANTED", "RDR-HYD-PLANTED"]:
            assert eid in by_id
            sig = by_id[eid]
            assert sig["severity"] == "HIGH"
            assert sig["action_required"] == "INVESTIGATE"
            assert sig["unique_cases"] >= 5
            assert sig["observed_rate_per_1000"] > sig["baseline_rate_per_1000"] * 2.5
            # Association-only language, never causal attribution or blame
            assert "not confirmed root cause" in sig["rationale"].lower()

        # Negative control must NOT high-alert
        ctrl = by_id["BAT-CONTROL-001"]
        assert ctrl["unique_cases"] <= 2
        assert ctrl["severity"] == "LOW"
        assert ctrl["action_required"] == "DASHBOARD_ONLY"


def test_phase4_capa_lifecycle_and_qa_closure(tmp_path: Path):
    db_file = tmp_path / "p4_capa.db"
    app = create_app(db_path=db_file)
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/ops/capa",
            headers={"X-Role": "ops_manager", "X-Actor-Id": "ops-1"},
            json={
                "entity_type": "batch",
                "entity_id": "BAT-PLANTED-001",
                "containment_action": "Hold remaining batch stock",
                "corrective_action": "Inspect chilling and pouch sealing line",
            },
        )
        assert created.status_code == 200
        capa_id = created.json()["capa_id"]

        # Ops manager cannot verify-close a CAPA (QA-only)
        ops_close = client.post(
            f"/api/v1/ops/capa/{capa_id}",
            headers={"X-Role": "ops_manager"},
            json={"status": "VERIFIED_CLOSED", "effectiveness_notes": "Checked"},
        )
        assert ops_close.status_code == 403

        # QA reviewer cannot close without effectiveness notes
        qa_no_notes = client.post(
            f"/api/v1/ops/capa/{capa_id}",
            headers={"X-Role": "qa_reviewer"},
            json={"status": "VERIFIED_CLOSED", "effectiveness_notes": ""},
        )
        assert qa_no_notes.status_code == 400

        # QA reviewer closes with effectiveness evidence
        qa_ok = client.post(
            f"/api/v1/ops/capa/{capa_id}",
            headers={"X-Role": "qa_reviewer", "X-Actor-Id": "qa-lead"},
            json={
                "status": "VERIFIED_CLOSED",
                "effectiveness_notes": "Follow-up window rate returned to 0.8/1k.",
            },
        )
        assert qa_ok.status_code == 200
        assert qa_ok.json()["status"] == "VERIFIED_CLOSED"
        assert qa_ok.json()["verified_by"] == "qa-lead"
