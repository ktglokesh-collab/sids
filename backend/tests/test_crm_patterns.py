"""Tests for CRM Customer 360, New Account Creation, Autonomous Chatbot, and Area/Account Patterns."""

from pathlib import Path
from fastapi.testclient import TestClient

from app.main import create_app


def test_all_five_crm_pattern_scenarios_and_new_account(tmp_path: Path):
    db_file = tmp_path / "p_crm.db"
    app = create_app(db_path=db_file)
    with TestClient(app) as client:
        # 1. Area Logistics Issue (CUST-DEMO-AREA in Madhapur -> auto-escalates to OPS_MANAGER)
        r_area = client.post(
            "/api/v1/customer/chat",
            json={
                "customer_id": "CUST-DEMO-AREA",
                "message": "Morning milk missed again in Madhapur today!",
            },
        )
        assert r_area.status_code == 200
        b_area = r_area.json()
        assert b_area["pattern"]["pattern_verdict"] == "AREA_LOGISTICS_ISSUE"
        assert b_area["pattern"]["autonomous_resolution"] is False
        assert b_area["pattern"]["escalation_target"] == "OPS_MANAGER"
        assert b_area["status"] == "ESCALATED"

        # 2. Policy Misuse (CUST-DEMO-MISUSE with 3 prior packaging claims -> autonomous polite decline)
        r_misuse = client.post(
            "/api/v1/customer/chat",
            json={
                "customer_id": "CUST-DEMO-MISUSE",
                "message": "Packet leak ho raha hai, milk pouch damaged again.",
            },
        )
        assert r_misuse.status_code == 200
        b_misuse = r_misuse.json()
        assert b_misuse["pattern"]["pattern_verdict"] == "POLICY_MISUSE_PACKAGING"
        assert b_misuse["pattern"]["autonomous_resolution"] is True
        assert b_misuse["status"] == "RESOLVED"
        assert "unable to approve an additional replacement or refund" in b_misuse["bot_reply"].lower()

        # 3. Batch Quality Spike (CUST-DEMO-BATCH on BAT-PLANTED-001 -> QA_REVIEWER)
        r_batch = client.post(
            "/api/v1/customer/chat",
            json={
                "customer_id": "CUST-DEMO-BATCH",
                "message": "పాలు విరిగిపోయాయి, వాసన వస్తోంది.",
            },
        )
        assert r_batch.status_code == 200
        b_batch = r_batch.json()
        assert b_batch["pattern"]["pattern_verdict"] == "BATCH_QUALITY_SPIKE"
        assert b_batch["pattern"]["escalation_target"] == "QA_REVIEWER"
        assert b_batch["status"] == "ESCALATED"

        # 4. Isolated Account Tamper Risk (CUST-DEMO-TAMPER in clean Indiranagar -> flagged to AGENT)
        r_tamper = client.post(
            "/api/v1/customer/chat",
            json={
                "customer_id": "CUST-DEMO-TAMPER",
                "message": "Doodh aaj phir nahi aaya, missed delivery.",
            },
        )
        assert r_tamper.status_code == 200
        b_tamper = r_tamper.json()
        assert b_tamper["pattern"]["pattern_verdict"] == "ISOLATED_ACCOUNT_TAMPER_RISK"
        assert b_tamper["pattern"]["escalation_target"] == "AGENT"
        assert b_tamper["status"] == "PENDING_APPROVAL"

        # 5. Clean Account Subscription Inquiry -> Autonomous Bot Resolution
        r_clean = client.post(
            "/api/v1/customer/chat",
            json={
                "customer_id": "CUST-DEMO-CLEAN",
                "message": "Hi, I want to pause my subscription for 2 days next week.",
            },
        )
        assert r_clean.status_code == 200
        b_clean = r_clean.json()
        assert b_clean["pattern"]["autonomous_resolution"] is True
        assert b_clean["status"] == "RESOLVED"

        # 6. Create Brand-New Account + Verify Customer 360 isolation
        new_acc = client.post(
            "/api/v1/customers",
            json={
                "display_name": "Karthik Varma",
                "city": "Hyderabad",
                "area": "Gachibowli",
                "preferred_language": "en",
                "product_id": "MILK_COW_1L",
                "quantity": 2,
            },
        )
        assert new_acc.status_code == 200
        new_cid = new_acc.json()["customer_id"]
        c360 = client.get(f"/api/v1/customers/{new_cid}/360")
        assert c360.status_code == 200
        assert c360.json()["customer"]["area"] == "Gachibowli"
        assert len(c360.json()["orders"]) == 1
        assert len(c360.json()["prior_cases"]) == 0
