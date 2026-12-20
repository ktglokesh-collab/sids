"""Tests for persisted chat sessions, 5-stage agentic pipeline, observability, and v3 corpus seeding."""

import sys
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def test_persisted_session_threading_and_5_stage_agent_trace(tmp_path: Path):
    app = create_app(db_path=tmp_path / "sessions.db")
    with TestClient(app) as client:
        cust_headers = {
            "X-Role": "customer",
            "X-Actor-Id": "CUST-DEMO-CLEAN",
            "X-Customer-Id": "CUST-DEMO-CLEAN",
        }

        # 1. Create persisted session explicitly
        r_sess = client.post(
            "/api/v1/sessions?customer_id=CUST-DEMO-CLEAN&title=Morning%20Pouch%20Issue",
            headers=cust_headers,
        )
        assert r_sess.status_code == 200
        assert "X-Request-ID" in r_sess.headers
        sess_id = r_sess.json()["session_id"]

        # 2. First customer chat message binds to sess_id & creates new case
        r_m1 = client.post(
            "/api/v1/customer/chat",
            headers=cust_headers,
            json={
                "customer_id": "CUST-DEMO-CLEAN",
                "session_id": sess_id,
                "message": "Morning milk pouch was leaking slightly in delivery.",
            },
        )
        assert r_m1.status_code == 200
        b1 = r_m1.json()
        assert b1["session_id"] == sess_id
        case_id = b1["case_id"]
        assert b1["agent_run"]["autonomy_tier"].startswith("L")
        assert len(b1["agent_run"]["steps"]) == 5

        # 3. Second message in same session threads onto SAME case as repeat contact #2
        r_m2 = client.post(
            "/api/v1/customer/chat",
            headers=cust_headers,
            json={
                "customer_id": "CUST-DEMO-CLEAN",
                "session_id": sess_id,
                "message": "Checking again — pouch seal is dripping on the counter.",
            },
        )
        assert r_m2.status_code == 200
        b2 = r_m2.json()
        assert b2["case_id"] == case_id
        assert b2["agent_run"]["autonomy_tier"] in {
            "L2_GUIDED_AGENT_DRAFT",
            "L2_SPECIALIST_ESCALATE",
        }
        assert len(b2["agent_run"]["steps"]) == 5

        # 3b. Separate session with food-safety cue triggers L1_URGENT_ESCALATE + QA gate
        r_safe = client.post(
            "/api/v1/customer/chat",
            headers=cust_headers,
            json={
                "customer_id": "CUST-DEMO-CLEAN",
                "message": "Found a small plastic piece inside my milk pouch today.",
            },
        )
        assert r_safe.status_code == 200
        assert r_safe.json()["status"] == "ESCALATED"
        assert r_safe.json()["agent_run"]["autonomy_tier"] == "L1_URGENT_ESCALATE"

        # 4. Reload session detail & confirm all 4 turns persisted cleanly
        r_hist = client.get(f"/api/v1/sessions/{sess_id}", headers=cust_headers)
        assert r_hist.status_code == 200
        hist = r_hist.json()
        assert hist["session"]["active_case_id"] == case_id
        assert len(hist["messages"]) == 4
        assert [m["sender"] for m in hist["messages"]] == [
            "customer",
            "assistant",
            "customer",
            "assistant",
        ]

        # 5. IDOR protection: other customer gets canonical 403 error envelope
        r_idor = client.get(
            f"/api/v1/sessions/{sess_id}",
            headers={
                "X-Role": "customer",
                "X-Actor-Id": "CUST-DEMO-AREA",
                "X-Customer-Id": "CUST-DEMO-AREA",
            },
        )
        assert r_idor.status_code == 403
        assert r_idor.json()["error"]["code"] == "FORBIDDEN"
        assert "request_id" in r_idor.json()["error"]

        # 6. Agent trace endpoint blocked for customers, visible for staff
        r_trace_forbid = client.get(
            f"/api/v1/cases/{case_id}/agent-trace",
            headers=cust_headers,
        )
        assert r_trace_forbid.status_code == 403

        staff_headers = {"X-Role": "agent", "X-Actor-Id": "agent-hyd-01"}
        r_trace = client.get(
            f"/api/v1/cases/{case_id}/agent-trace",
            headers=staff_headers,
        )
        assert r_trace.status_code == 200
        trace_data = r_trace.json()
        assert len(trace_data["runs"]) == 2
        assert len(trace_data["runs"][0]["steps"]) == 5
        assert len(trace_data["source_snapshots"]) >= 1

        # 7. Confirm repeat contact tracked on case detail
        r_case = client.get(f"/api/v1/cases/{case_id}", headers=staff_headers)
        assert r_case.status_code == 200
        interactions = r_case.json()["interactions"]
        assert len(interactions) == 2
        assert interactions[1]["contact_sequence"] == 2
        assert interactions[1]["is_repeat_contact"] is True


def test_observability_runtime_metrics_and_exports(tmp_path: Path):
    app = create_app(db_path=tmp_path / "obs.db")
    with TestClient(app) as client:
        ops_headers = {"X-Role": "ops_manager", "X-Actor-Id": "ops-mgr-01"}

        # Missing case triggers canonical NOT_FOUND + X-Request-ID
        r_nf = client.get("/api/v1/cases/CASE-DOES-NOT-EXIST", headers=ops_headers)
        assert r_nf.status_code == 404
        assert r_nf.json()["error"]["code"] == "NOT_FOUND"
        assert r_nf.headers.get("X-Request-ID")

        # Runtime telemetry + seeded demo session presence
        r_rtm = client.get("/api/v1/metrics/runtime", headers=ops_headers)
        assert r_rtm.status_code == 200
        rtm = r_rtm.json()
        assert rtm["runtime"]["requests_total"] >= 1
        assert rtm["storage"]["sessions"] >= 1
        assert rtm["storage"]["agent_runs"] >= 1
        assert rtm["storage"]["qa_conclusions"] >= 1

        # Seeded session for CUST-DEMO-AREA survives app startup cleanly
        r_area_sess = client.get(
            "/api/v1/sessions/SESS-DEMO-AREA-1",
            headers={
                "X-Role": "customer",
                "X-Actor-Id": "CUST-DEMO-AREA",
                "X-Customer-Id": "CUST-DEMO-AREA",
            },
        )
        assert r_area_sess.status_code == 200
        assert len(r_area_sess.json()["messages"]) == 2

        # Exports return valid payloads
        r_csv = client.get("/api/v1/ops/export/incidents.csv", headers=ops_headers)
        assert r_csv.status_code == 200
        assert "incident_id" in r_csv.text

        r_json = client.get("/api/v1/ops/export/audit.json", headers=ops_headers)
        assert r_json.status_code == 200
        assert r_json.json()["synthetic_demo_only"] is True


def test_seed_v3_corpus_bulk_loader(tmp_path: Path):
    backend_root = Path(__file__).resolve().parent.parent
    if str(backend_root) not in sys.path:
        sys.path.insert(0, str(backend_root))
    from scripts.seed_v3_corpus import V3_DIR, load_v3_into_db

    assert V3_DIR.exists(), f"Missing synthetic_v3 corpus at {V3_DIR}"
    summary = load_v3_into_db(db_path=tmp_path / "bulk_v3.db")
    assert summary["orders"] >= 10000
    assert summary["cases"] >= 2200
    assert summary["interactions"] >= 2640


def test_clean_account_simulated_wallet_refund_and_streaming(tmp_path: Path):
    import json as json_mod

    app = create_app(db_path=tmp_path / "refund_stream.db")
    with TestClient(app) as client:
        # 1. Policy KB endpoint is loaded and accessible
        r_kb = client.get("/api/v1/policy/kb")
        assert r_kb.status_code == 200
        kb_ids = {k["kb_id"] for k in r_kb.json()["kb_articles"]}
        assert {"POL-WALLET-01", "POL-SAFETY-01", "POL-AREA-02"}.issubset(kb_ids)

        cust_headers = {
            "X-Role": "customer",
            "X-Actor-Id": "CUST-DEMO-CLEAN",
            "X-Customer-Id": "CUST-DEMO-CLEAN",
        }

        # 2. Stream clean missed delivery on ORD-DEMO-CLEAN-2 (NOT_DELIVERED, Rs 190) -> simulates Wallet Credit
        r_stream = client.post(
            "/api/v1/customer/chat/stream",
            headers=cust_headers,
            json={
                "customer_id": "CUST-DEMO-CLEAN",
                "order_id": "ORD-DEMO-CLEAN-2",
                "message": "My morning A2 milk order ORD-DEMO-CLEAN-2 did not arrive today, please refund to my wallet.",
                "pace_ms": 0,
            },
        )
        assert r_stream.status_code == 200
        events = [json_mod.loads(line) for line in r_stream.text.splitlines() if line.strip()]
        step_ids = [e["step_id"] for e in events if e["type"] == "step" and e["status"] == "done"]
        assert step_ids == [
            "session_history",
            "understanding",
            "current_order",
            "policy_check",
            "remedy_and_llm",
        ]

        result = [e["payload"] for e in events if e["type"] == "result"][0]
        assert result["status"] == "RESOLVED"
        assert result["agent_run"]["autonomy_tier"] == "L3_SAFE_AUTONOMOUS"
        assert result["simulated_remedy"]["executed"] is True
        assert result["simulated_remedy"]["remedy_type"] == "SIMULATED_WALLET_CREDIT"
        assert result["simulated_remedy"]["amount_inr"] == 190.0
        assert result["simulated_remedy"]["policy_clause"] == "POL-WALLET-01"
        assert "190" in result["bot_reply"]

        # 3. Verify balance reflected on Customer 360 & trace API
        r_360 = client.get("/api/v1/customers/CUST-DEMO-CLEAN/360", headers=cust_headers)
        assert r_360.status_code == 200
        assert r_360.json()["simulated_wallet_balance_inr"] == 190.0
        assert len(r_360.json()["wallet_credits"]) == 1

        r_trace = client.get(
            f"/api/v1/cases/{result['case_id']}/agent-trace",
            headers={"X-Role": "agent", "X-Actor-Id": "agent-1"},
        )
        assert r_trace.status_code == 200
        assert len(r_trace.json()["simulated_remedies"]) == 1
        assert r_trace.json()["interpretation"]["routed_label"] == "Auto-Credited (Demo Wallet)"

        # 4. Customer stream for repeat-history/area account hides peer & internal policy verdicts,
        #    while Support Agent trace reveals plain-English interpretation ("repeated 2 time(s)", neighbors)
        area_headers = {
            "X-Role": "customer",
            "X-Actor-Id": "CUST-DEMO-AREA",
            "X-Customer-Id": "CUST-DEMO-AREA",
        }
        r_area = client.post(
            "/api/v1/customer/chat/stream",
            headers=area_headers,
            json={
                "customer_id": "CUST-DEMO-AREA",
                "message": "Aaj subah doodh nahi aaya, missed delivery.",
                "pace_ms": 0,
            },
        )
        assert r_area.status_code == 200
        area_events = [json_mod.loads(line) for line in r_area.text.splitlines() if line.strip()]
        area_result = [e["payload"] for e in area_events if e["type"] == "result"][0]
        step_details_text = " ".join(e["detail"] for e in area_events if e["type"] == "step")
        assert "neighbors" not in area_result["bot_reply"].lower()
        assert "area_logistics_issue" not in step_details_text.lower()
        assert "peers:" not in step_details_text.lower()

        # Reloaded customer session messages also stay clean (no pattern or peer notes leaked)
        r_sess = client.get(f"/api/v1/sessions/{area_result['session_id']}", headers=area_headers)
        assert r_sess.status_code == 200
        bot_msg = r_sess.json()["messages"][-1]
        assert "pattern" not in bot_msg["meta"]

        # Staff agent trace clearly explains repeat history & area pattern in plain English
        r_area_trace = client.get(
            f"/api/v1/cases/{area_result['case_id']}/agent-trace",
            headers={"X-Role": "agent", "X-Actor-Id": "agent-1"},
        )
        assert r_area_trace.status_code == 200
        interp = r_area_trace.json()["interpretation"]
        assert "repeated" in interp["headline"].lower()
        assert "madhapur" in interp["area_pattern_note"].lower()
        assert interp["routed_label"] == "Raised to Operations"


def test_high_autonomy_autopilot_sweep_auto_capas_and_override(tmp_path: Path):
    app = create_app(db_path=tmp_path / "autopilot.db")
    with TestClient(app) as client:
        cust_headers = {
            "X-Role": "customer",
            "X-Actor-Id": "CUST-DEMO-CLEAN",
            "X-Customer-Id": "CUST-DEMO-CLEAN",
        }
        ops_headers = {"X-Role": "ops_manager", "X-Actor-Id": "ops-mgr-01"}

        # 1. Clean account delayed delivery autonomously resolves with ₹25 care gesture credit
        r_delay = client.post(
            "/api/v1/customer/chat",
            headers=cust_headers,
            json={
                "customer_id": "CUST-DEMO-CLEAN",
                "order_id": "ORD-DEMO-CLEAN-1",
                "message": "My milk arrived very late after 8 am today.",
            },
        )
        assert r_delay.status_code == 200
        d_body = r_delay.json()
        assert d_body["status"] == "RESOLVED"
        assert d_body["agent_run"]["autonomy_tier"] == "L3_SAFE_AUTONOMOUS"
        assert d_body["simulated_remedy"]["amount_inr"] == 25.0
        assert d_body["simulated_remedy"]["policy_clause"] == "POL-DELAY-01"

        # 2. Customer role cannot run Autopilot sweep
        r_forbid = client.post("/api/v1/agent/autopilot/sweep", headers=cust_headers)
        assert r_forbid.status_code == 403

        # 3. Staff runs Autopilot sweep across seeded queue -> achieves high autonomous resolution + auto-CAPAs
        r_sweep = client.post("/api/v1/agent/autopilot/sweep?max_cases=500", headers=ops_headers)
        assert r_sweep.status_code == 200
        sw = r_sweep.json()
        assert sw["scanned"] >= 300
        assert sw["autonomously_resolved"] >= 100
        assert sw["auto_capas_created"] >= 2
        assert sw["stats"]["autonomy_rate_pct"] >= 50.0
        assert "L3" in sw["stats"]["maturity_level"]

        # 4. AI_RESOLVED queue filter returns AI-handled cases cleanly
        r_q_ai = client.get(
            "/api/v1/queue?status=AI_RESOLVED&limit=20",
            headers={"X-Role": "agent", "X-Actor-Id": "agent-1"},
        )
        assert r_q_ai.status_code == 200
        assert len(r_q_ai.json()["items"]) >= 1

        # 5. Supervisor override reopens an AI-resolved case with rationale
        ai_cid = d_body["case_id"]
        r_ovr = client.post(
            f"/api/v1/cases/{ai_cid}/override",
            headers={"X-Role": "agent", "X-Actor-Id": "supervisor-01"},
            json={"rationale": "Supervisor spot check on morning route.", "expected_case_version": 1},
        )
        assert r_ovr.status_code == 200
        assert r_ovr.json()["new_status"] == "PENDING_APPROVAL"
        assert r_ovr.json()["version"] == 2
