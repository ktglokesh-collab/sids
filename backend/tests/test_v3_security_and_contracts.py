"""Comprehensive v3 Security, Contract, Optimistic Locking, Attachment, and E2E Tests."""

import base64
import io
from pathlib import Path
from fastapi.testclient import TestClient
from PIL import Image

from app.adapters.synthetic_demo import SyntheticDemoAdapter
from app.db import get_connection, seed_synthetic_data
from app.main import create_app
from app.ports import (
    BatchTraceabilityPort,
    CustomerLookupPort,
    DeliveryLookupPort,
    DispatchLookupPort,
    OrderLookupPort,
    OutboundMessagePort,
    PolicySourcePort,
    RefundOrReplacementPort,
    RouteRiderLookupPort,
)


def _make_png_b64() -> str:
    img = Image.new("RGB", (120, 120), (220, 240, 245))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def test_connector_port_contracts_and_disabled_refund_port(tmp_path: Path):
    conn = get_connection(tmp_path / "ports.db")
    seed_synthetic_data(conn)
    adapter = SyntheticDemoAdapter(conn)

    assert isinstance(adapter, CustomerLookupPort)
    assert isinstance(adapter, OrderLookupPort)
    assert isinstance(adapter, DispatchLookupPort)
    assert isinstance(adapter, BatchTraceabilityPort)
    assert isinstance(adapter, DeliveryLookupPort)
    assert isinstance(adapter, RouteRiderLookupPort)
    assert isinstance(adapter, PolicySourcePort)
    assert isinstance(adapter, OutboundMessagePort)
    assert isinstance(adapter, RefundOrReplacementPort)

    remedy = adapter.execute_remedy("CASE-1", "ORD-1", "REFUND", 66.0)
    assert remedy.executed is False
    assert remedy.disabled is True
    assert remedy.status == "DISABLED_IN_DEMO_MODE"

    out = adapter.send_customer_reply("CASE-1", "CUST-1", "Test reply", "en")
    assert out.simulated is True
    assert out.status == "SIMULATED_SENT"
    conn.close()


def test_security_idor_rbac_upload_and_optimistic_locking(tmp_path: Path):
    app = create_app(db_path=tmp_path / "sec.db")
    with TestClient(app) as client:
        # 1. Readiness check
        r_ready = client.get("/api/v1/ready")
        assert r_ready.status_code == 200
        assert r_ready.json()["refund_port_enabled"] is False

        # 2. Customer submits Telugu-English complaint with valid PNG
        r_chat = client.post(
            "/api/v1/customer/chat",
            json={
                "customer_id": "CUST-DEMO-AREA",
                "message": "Milk pouch leak ayindi, order 12345 lo one packet only.",
                "has_attachment": True,
                "image_base64": _make_png_b64(),
            },
        )
        assert r_chat.status_code == 200
        cid = r_chat.json()["case_id"]
        assert r_chat.json()["understanding"]["language_code"] in {"te-Latn", "en"}
        assert r_chat.json()["understanding"]["extracted_order_ref"] == "ORD-12345"

        # 3. Malicious non-image upload rejected with 400
        r_bad_img = client.post(
            "/api/v1/attachments/upload-base64",
            headers={"X-Role": "customer", "X-Actor-Id": "CUST-DEMO-AREA", "X-Customer-Id": "CUST-DEMO-AREA"},
            json={
                "filename": "evil.exe",
                "image_base64": base64.b64encode(b"MZ_NOT_AN_IMAGE").decode("ascii"),
            },
        )
        assert r_bad_img.status_code == 400

        # 4. IDOR: another customer cannot request handoff on CUST-DEMO-AREA's case
        r_idor = client.post(
            f"/api/v1/cases/{cid}/handoff",
            headers={"X-Role": "customer", "X-Actor-Id": "CUST-DEMO-CLEAN", "X-Customer-Id": "CUST-DEMO-CLEAN"},
            json={"reason": "Trying to access another customer case"},
        )
        assert r_idor.status_code == 403

        # 5. Role bypass: Agent cannot record human QA conclusion or access incidents
        r_qa_forbid = client.post(
            f"/api/v1/cases/{cid}/qa-conclusion",
            headers={"X-Role": "agent", "X-Actor-Id": "agent-1"},
            json={"finding_status": "SAFE_TO_CLOSE", "checklist": {}, "conclusion_notes": "Attempt"},
        )
        assert r_qa_forbid.status_code == 403

        r_inc_forbid = client.get(
            "/api/v1/incidents",
            headers={"X-Role": "agent", "X-Actor-Id": "agent-1"},
        )
        assert r_inc_forbid.status_code == 403

        # 6. Agent inspects 4-class evidence & tests optimistic locking + idempotency
        r_ev = client.get(
            f"/api/v1/cases/{cid}/evidence",
            headers={"X-Role": "agent", "X-Actor-Id": "agent-1"},
        )
        assert r_ev.status_code == 200
        ev_body = r_ev.json()
        assert len(ev_body["evidence_classes"]["1_customer_claims"]) >= 1
        assert len(ev_body["evidence_classes"]["2_visual_observations"]) == 1
        ver = ev_body["case_version"]

        # Stale version -> 409 Conflict
        r_stale = client.post(
            f"/api/v1/cases/{cid}/decision-v3",
            headers={"X-Role": "agent", "X-Actor-Id": "agent-1"},
            json={"action": "APPROVE", "expected_case_version": 999},
        )
        assert r_stale.status_code == 409

        # Correct version + Idempotency-Key -> 200 and simulated outbound
        r_ok = client.post(
            f"/api/v1/cases/{cid}/decision-v3",
            headers={"X-Role": "agent", "X-Actor-Id": "agent-1", "Idempotency-Key": "idem-key-1"},
            json={"action": "APPROVE", "expected_case_version": ver, "send_reply": True},
        )
        assert r_ok.status_code == 200
        assert r_ok.json()["outbound_result"]["status"] == "SIMULATED_SENT"

        # Idempotent replay returns exact same response without 409
        r_replay = client.post(
            f"/api/v1/cases/{cid}/decision-v3",
            headers={"X-Role": "agent", "X-Actor-Id": "agent-1", "Idempotency-Key": "idem-key-1"},
            json={"action": "APPROVE", "expected_case_version": ver, "send_reply": True},
        )
        assert r_replay.status_code == 200
        assert r_replay.json()["version"] == r_ok.json()["version"]


def test_incident_investigation_and_disposition_lifecycle(tmp_path: Path):
    app = create_app(db_path=tmp_path / "inc.db")
    with TestClient(app) as client:
        r_incs = client.get(
            "/api/v1/incidents",
            headers={"X-Role": "ops_manager", "X-Actor-Id": "ops-1"},
        )
        assert r_incs.status_code == 200
        incidents = r_incs.json()
        assert len(incidents) >= 1
        inc = incidents[0]
        assert "ci_low" in inc and "ci_high" in inc
        inc_id = inc["incident_id"]

        r_assign = client.post(
            f"/api/v1/incidents/{inc_id}/assign",
            headers={"X-Role": "ops_manager", "X-Actor-Id": "ops-1"},
            json={"owner_id": "ops-lead-hyd", "owner_role": "ops_manager"},
        )
        assert r_assign.status_code == 200
        assert r_assign.json()["owner_id"] == "ops-lead-hyd"

        r_disp = client.post(
            f"/api/v1/incidents/{inc_id}/disposition",
            headers={"X-Role": "ops_manager", "X-Actor-Id": "ops-1"},
            json={
                "disposition": "CONFIRMED_OPERATIONAL_ISSUE",
                "evidence_notes": "Verified batch seal defect in QA retention sample.",
            },
        )
        assert r_disp.status_code == 200
        assert r_disp.json()["disposition"] == "CONFIRMED_OPERATIONAL_ISSUE"
