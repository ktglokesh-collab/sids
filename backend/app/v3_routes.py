"""ResolveIQ v3 API routes: attachments, queue, 4-class evidence, optimistic locking, QA & Incident Investigation."""

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from .adapters.synthetic_demo import SyntheticDemoAdapter
from .attachments import (
    decode_base64_image,
    process_and_store_image,
    sign_attachment_token,
    verify_attachment_token,
)
from .db import record_audit_event
from .incident_detector import (
    add_incident_note,
    assign_incident_owner,
    record_incident_disposition,
    sync_and_list_incidents,
)
from .models import ActorContext, Role
from .policy_engine import evaluate_policy
from .ai_gateway import analyze_complaint
from .context_resolver import resolve_context
from .models import ClassifierPayload
from .workflow import DecisionAction, target_status_for_action, validate_transition


class Base64UploadRequest(BaseModel):
    filename: Optional[str] = "upload.png"
    image_base64: str
    case_id: Optional[str] = None
    ticket_id: Optional[str] = None


class HandoffRequest(BaseModel):
    reason: str = "Customer requested human support agent."


class QaConclusionRequest(BaseModel):
    finding_status: str  # CONFIRMED_DEFECT | NOT_SUBSTANTIATED | MORE_EVIDENCE_REQUIRED | SAFE_TO_CLOSE
    checklist: dict[str, bool]
    conclusion_notes: str


class DecisionV3Request(BaseModel):
    action: DecisionAction
    expected_case_version: Optional[int] = None
    rationale: Optional[str] = None
    edited_reply_text: Optional[str] = None
    send_reply: bool = True


class IncidentAssignRequest(BaseModel):
    owner_id: str
    owner_role: str = "ops_manager"


class IncidentNoteRequest(BaseModel):
    hypothesis: Optional[str] = None
    evidence_notes: str


class IncidentDispositionRequest(BaseModel):
    disposition: str
    evidence_notes: str


class CustomerChatStreamRequest(BaseModel):
    customer_id: str
    message: str
    order_id: Optional[str] = None
    has_attachment: bool = False
    image_base64: Optional[str] = None
    session_id: Optional[str] = None
    pace_ms: int = 220


class OverrideCaseRequest(BaseModel):
    expected_case_version: Optional[int] = None
    rationale: str


def register_v3_routes(app, get_actor_dep) -> None:
    router = APIRouter(prefix="/api/v1")

    def db() -> sqlite3.Connection:
        return app.state.db

    @router.get("/ready")
    def readiness():
        conn = db()
        try:
            conn.execute("SELECT 1").fetchone()
            pv_count = conn.execute("SELECT COUNT(*) FROM policy_versions").fetchone()[0]
            return {
                "status": "ready",
                "demo_mode": True,
                "live_sids_farm_connected": False,
                "refund_port_enabled": False,
                "outbound_port_mode": "SIMULATED_ONLY",
                "policy_versions_loaded": pv_count,
            }
        except Exception as exc:
            raise HTTPException(status_code=503, detail=f"Not ready: {exc}") from exc

    @router.post("/attachments/upload")
    async def upload_attachment_file(
        file: UploadFile = File(...),
        case_id: Optional[str] = Query(default=None),
        ticket_id: Optional[str] = Query(default=None),
        actor: ActorContext = Depends(get_actor_dep),
    ):
        raw = await file.read()
        try:
            meta = process_and_store_image(
                db(), raw, original_filename=file.filename, case_id=case_id, ticket_id=ticket_id
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        record_audit_event(
            db(),
            entity_type="attachment",
            entity_id=meta["attachment_id"],
            action="ATTACHMENT_UPLOADED",
            actor_role=actor.role.value,
            actor_id=actor.actor_id,
            details={"media_type": meta["media_type"], "byte_size": meta["byte_size"], "exif_stripped": True},
        )
        return meta

    @router.post("/attachments/upload-base64")
    def upload_attachment_b64(
        payload: Base64UploadRequest,
        actor: ActorContext = Depends(get_actor_dep),
    ):
        try:
            raw = decode_base64_image(payload.image_base64)
            meta = process_and_store_image(
                db(),
                raw,
                original_filename=payload.filename,
                case_id=payload.case_id,
                ticket_id=payload.ticket_id,
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        record_audit_event(
            db(),
            entity_type="attachment",
            entity_id=meta["attachment_id"],
            action="ATTACHMENT_UPLOADED",
            actor_role=actor.role.value,
            actor_id=actor.actor_id,
            details={"media_type": meta["media_type"], "byte_size": meta["byte_size"], "exif_stripped": True},
        )
        return meta

    @router.get("/attachments/{attachment_id}")
    def get_attachment(
        attachment_id: str,
        token: Optional[str] = Query(default=None),
        thumb: bool = Query(default=False),
        actor: ActorContext = Depends(get_actor_dep),
    ):
        row = db().execute(
            "SELECT * FROM attachments_storage WHERE attachment_id = ?", (attachment_id,)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Attachment not found")

        # Enforce RBAC or valid signed short-lived token + customer ownership check
        if actor.role == Role.CUSTOMER:
            if row["case_id"]:
                case_row = db().execute(
                    "SELECT customer_id FROM cases WHERE case_id = ?", (row["case_id"],)
                ).fetchone()
                if case_row and case_row["customer_id"] != actor.customer_id:
                    raise HTTPException(status_code=403, detail="Forbidden: attachment belongs to another customer.")
            elif not token or not verify_attachment_token(attachment_id, token):
                raise HTTPException(status_code=403, detail="Forbidden: valid signed token required.")
        elif token is not None and not verify_attachment_token(attachment_id, token):
            raise HTTPException(status_code=403, detail="Expired or invalid attachment token.")

        path = Path(row["thumbnail_path"] if (thumb and row["thumbnail_path"]) else row["storage_path"])
        if not path.exists():
            raise HTTPException(status_code=404, detail="Attachment file missing on storage")
        record_audit_event(
            db(),
            entity_type="attachment",
            entity_id=attachment_id,
            action="ATTACHMENT_ACCESSED",
            actor_role=actor.role.value,
            actor_id=actor.actor_id,
            details={"thumb": thumb},
        )
        return FileResponse(str(path), media_type="image/png" if thumb else row["media_type"])

    @router.get("/queue")
    def get_agent_queue(
        search: Optional[str] = Query(default=None),
        status: Optional[str] = Query(default=None),
        urgency: Optional[str] = Query(default=None),
        language: Optional[str] = Query(default=None),
        category: Optional[str] = Query(default=None),
        qa_only: bool = Query(default=False),
        sort: str = Query(default="urgency"),
        limit: int = Query(default=100, ge=1, le=500),
        actor: ActorContext = Depends(get_actor_dep),
    ):
        if actor.role not in {Role.AGENT, Role.OPS_MANAGER, Role.QA_REVIEWER, Role.ADMIN}:
            raise HTTPException(status_code=403, detail="Queue access requires staff role.")

        conn = db()
        rows = conn.execute(
            """
            SELECT
                c.case_id, c.customer_id, c.status, c.channel, c.city,
                c.created_at_ist, c.updated_at_ist, COALESCE(c.version, 1) AS version,
                c.assigned_to, COALESCE(c.qa_escalated, 0) AS qa_escalated,
                COUNT(i.ticket_id) AS interaction_count,
                MAX(i.is_repeat_contact) AS has_repeat,
                (SELECT i2.ticket_id FROM interactions i2 WHERE i2.case_id = c.case_id ORDER BY i2.contact_sequence DESC LIMIT 1) AS latest_ticket_id,
                (SELECT i2.complaint_text FROM interactions i2 WHERE i2.case_id = c.case_id ORDER BY i2.contact_sequence DESC LIMIT 1) AS latest_complaint_text,
                (SELECT i2.customer_provided_order_ref FROM interactions i2 WHERE i2.case_id = c.case_id ORDER BY i2.contact_sequence DESC LIMIT 1) AS order_ref,
                u.category AS ai_category,
                u.urgency AS ai_urgency,
                u.language_code AS language_code,
                u.food_safety_cue AS food_safety_cue,
                pr.recommendation AS policy_recommendation,
                pr.policy_version AS policy_version
            FROM cases c
            JOIN interactions i ON i.case_id = c.case_id
            LEFT JOIN understanding_outputs u ON u.case_id = c.case_id
            LEFT JOIN policy_recommendations pr ON pr.case_id = c.case_id
            GROUP BY c.case_id
            """
        ).fetchall()

        all_items = [dict(r) for r in rows]
        counts = {
            "total": len(all_items),
            "open_or_pending": sum(1 for x in all_items if x["status"] not in {"RESOLVED", "CLOSED"}),
            "exceptions_pending": sum(1 for x in all_items if x["status"] in {"OPEN", "PENDING_APPROVAL"}),
            "resolved": sum(1 for x in all_items if x["status"] in {"RESOLVED", "CLOSED"}),
            "ai_resolved": sum(
                1
                for x in all_items
                if x["status"] == "RESOLVED" and str(x.get("assigned_to") or "").startswith("ai-")
            ),
            "qa_escalated": sum(1 for x in all_items if x["qa_escalated"] or x["food_safety_cue"] or x["status"] == "ESCALATED"),
            "repeat_contacts": sum(1 for x in all_items if x["has_repeat"] or x["interaction_count"] > 1),
        }

        filtered = []
        q = (search or "").strip().lower()
        for item in all_items:
            if status and status != "ALL":
                if status == "ACTIVE" and item["status"] in {"RESOLVED", "CLOSED"}:
                    continue
                elif status == "EXCEPTIONS" and item["status"] not in {"OPEN", "PENDING_APPROVAL"}:
                    continue
                elif status == "AI_RESOLVED" and not (
                    item["status"] == "RESOLVED" and str(item.get("assigned_to") or "").startswith("ai-")
                ):
                    continue
                elif status not in {"ACTIVE", "EXCEPTIONS", "AI_RESOLVED"} and item["status"] != status:
                    continue
            if urgency and urgency != "ALL" and (item["ai_urgency"] or "MEDIUM") != urgency:
                continue
            if language and language != "ALL" and (item["language_code"] or "unknown") != language:
                continue
            if category and category != "ALL" and (item["ai_category"] or "OTHER") != category:
                continue
            if qa_only and not (item["qa_escalated"] or item["food_safety_cue"] or item["status"] == "ESCALATED"):
                continue
            if q:
                hay = " ".join([
                    str(item["case_id"] or ""),
                    str(item["order_ref"] or ""),
                    str(item["customer_id"] or ""),
                    str(item["latest_complaint_text"] or ""),
                ]).lower()
                if q not in hay:
                    continue
            filtered.append(item)

        urg_rank = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3, None: 4}
        if sort == "urgency":
            filtered.sort(key=lambda x: (urg_rank.get(x["ai_urgency"], 4), x["updated_at_ist"]), reverse=False)
        elif sort == "oldest":
            filtered.sort(key=lambda x: x["created_at_ist"])
        elif sort == "repeat":
            filtered.sort(key=lambda x: (-(x["interaction_count"] or 1), x["updated_at_ist"]))
        else:  # newest
            filtered.sort(key=lambda x: x["updated_at_ist"], reverse=True)

        return {"items": filtered[:limit], "total_filtered": len(filtered), "counts": counts}

    @router.post("/cases/{case_id}/handoff")
    def request_human_handoff(
        case_id: str,
        payload: HandoffRequest,
        actor: ActorContext = Depends(get_actor_dep),
    ):
        conn = db()
        case_row = conn.execute("SELECT * FROM cases WHERE case_id = ?", (case_id,)).fetchone()
        if not case_row:
            raise HTTPException(status_code=404, detail="Case not found")
        if actor.role == Role.CUSTOMER and case_row["customer_id"] != actor.customer_id:
            raise HTTPException(status_code=403, detail="Forbidden: cannot access another customer's case.")

        now_iso = datetime.now(timezone.utc).isoformat()
        conn.execute(
            "UPDATE cases SET status = 'ESCALATED', qa_escalated = 1, version = COALESCE(version, 1) + 1, updated_at_ist = ? WHERE case_id = ?",
            (now_iso, case_id),
        )
        conn.execute(
            """
            INSERT INTO customer_communications
            (case_id, direction, message_text, language_code, send_status, approved_by_role, approved_by_id, created_at)
            VALUES (?, 'INBOUND', ?, 'en', 'CUSTOMER_HANDOFF_REQUEST', ?, ?, ?)
            """,
            (case_id, f"[Human Handoff Requested] {payload.reason}", actor.role.value, actor.actor_id, now_iso),
        )
        record_audit_event(
            conn,
            entity_type="case",
            entity_id=case_id,
            action="HUMAN_HANDOFF_REQUESTED",
            actor_role=actor.role.value,
            actor_id=actor.actor_id,
            details={"reason": payload.reason},
        )
        conn.commit()
        return {"case_id": case_id, "status": "ESCALATED", "handoff_recorded": True}

    @router.post("/cases/{case_id}/qa-conclusion")
    def record_qa_conclusion(
        case_id: str,
        payload: QaConclusionRequest,
        actor: ActorContext = Depends(get_actor_dep),
    ):
        if actor.role not in {Role.QA_REVIEWER, Role.ADMIN}:
            raise HTTPException(status_code=403, detail="Only QA_REVIEWER or ADMIN can record human QA conclusions.")
        conn = db()
        case_row = conn.execute("SELECT * FROM cases WHERE case_id = ?", (case_id,)).fetchone()
        if not case_row:
            raise HTTPException(status_code=404, detail="Case not found")

        now_utc = datetime.now(timezone.utc).isoformat()
        cur = conn.execute(
            """
            INSERT INTO qa_conclusions
            (case_id, reviewer_id, reviewer_role, finding_status, checklist_json, conclusion_notes, is_human_authored, created_at_utc)
            VALUES (?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (
                case_id,
                actor.actor_id,
                actor.role.value,
                payload.finding_status,
                json.dumps(payload.checklist),
                payload.conclusion_notes,
                now_utc,
            ),
        )
        record_audit_event(
            conn,
            entity_type="case",
            entity_id=case_id,
            action="QA_CONCLUSION_RECORDED",
            actor_role=actor.role.value,
            actor_id=actor.actor_id,
            details={"finding_status": payload.finding_status, "is_human_authored": True},
        )
        conn.commit()
        return {
            "conclusion_id": cur.lastrowid,
            "case_id": case_id,
            "finding_status": payload.finding_status,
            "is_human_authored": True,
            "created_at_utc": now_utc,
        }

    @router.get("/cases/{case_id}/evidence")
    def get_case_evidence(case_id: str, actor: ActorContext = Depends(get_actor_dep)):
        if actor.role == Role.CUSTOMER:
            raise HTTPException(status_code=403, detail="Internal evidence view is staff-only.")
        conn = db()
        case_row = conn.execute("SELECT * FROM cases WHERE case_id = ?", (case_id,)).fetchone()
        if not case_row:
            raise HTTPException(status_code=404, detail="Case not found")

        interactions = conn.execute(
            "SELECT * FROM interactions WHERE case_id = ? ORDER BY contact_sequence ASC", (case_id,)
        ).fetchall()
        understanding = conn.execute(
            "SELECT * FROM understanding_outputs WHERE case_id = ?", (case_id,)
        ).fetchone()
        ctx_row = conn.execute(
            "SELECT * FROM context_snapshots WHERE case_id = ?", (case_id,)
        ).fetchone()
        attachments = conn.execute(
            "SELECT * FROM attachments_storage WHERE case_id = ? OR ticket_id IN (SELECT ticket_id FROM interactions WHERE case_id = ?)",
            (case_id, case_id),
        ).fetchall()
        qa_rows = conn.execute(
            "SELECT * FROM qa_conclusions WHERE case_id = ? ORDER BY conclusion_id DESC", (case_id,)
        ).fetchall()
        pol_row = conn.execute(
            "SELECT * FROM policy_recommendations WHERE case_id = ?", (case_id,)
        ).fetchone()

        adapter = SyntheticDemoAdapter(conn)
        source_envelopes = []
        if ctx_row and ctx_row["order_id"]:
            source_envelopes.append({"entity": "order", **adapter.get_order(ctx_row["order_id"]).model_dump()})
            source_envelopes.append({"entity": "dispatch", **adapter.get_dispatch_for_order(ctx_row["order_id"]).model_dump()})
            source_envelopes.append({"entity": "delivery", **adapter.get_delivery_for_order(ctx_row["order_id"]).model_dump()})
            if ctx_row["batch_id"]:
                source_envelopes.append({"entity": "batch", **adapter.get_batch(ctx_row["batch_id"]).model_dump()})
            if ctx_row["route_id"]:
                source_envelopes.append({"entity": "route", **adapter.get_route(ctx_row["route_id"]).model_dump()})
            if ctx_row["rider_id"]:
                source_envelopes.append({"entity": "rider", **adapter.get_rider(ctx_row["rider_id"]).model_dump()})

        att_list = []
        for a in attachments:
            d = dict(a)
            tok, _ = sign_attachment_token(d["attachment_id"])
            d["signed_token"] = tok
            d["visual_observations"] = json.loads(d["visual_observations_json"] or "[]")
            att_list.append(d)

        # Compute live policy checks if understanding + context exist
        policy_checks = []
        if pol_row and pol_row["checks_json"]:
            policy_checks = json.loads(pol_row["checks_json"])
        elif understanding and ctx_row:
            u_res = analyze_complaint(
                ClassifierPayload(
                    ticket_id=understanding["ticket_id"],
                    complaint_text=interactions[-1]["complaint_text"] if interactions else "",
                    has_attachment=bool(att_list),
                )
            )
            c_res = resolve_context(conn, understanding["ticket_id"], understanding["extracted_order_ref"])
            p_eval = evaluate_policy(conn, u_res, c_res, has_attachment=bool(att_list))
            policy_checks = [c.model_dump() for c in p_eval.checks]

        return {
            "case_id": case_id,
            "case_version": case_row["version"] if "version" in case_row.keys() else 1,
            "evidence_classes": {
                "1_customer_claims": [
                    {
                        "ticket_id": r["ticket_id"],
                        "contact_sequence": r["contact_sequence"],
                        "original_text": r["complaint_text"],
                        "created_at_ist": r["created_at_ist"],
                        "label": "CUSTOMER_CLAIM_UNVERIFIED",
                    }
                    for r in interactions
                ],
                "2_visual_observations": att_list,
                "3_source_system_facts": source_envelopes,
                "4_human_qa_conclusions": [
                    {
                        **dict(q),
                        "checklist": json.loads(q["checklist_json"] or "{}"),
                    }
                    for q in qa_rows
                ],
            },
            "policy_checks": policy_checks,
            "demo_disclosure": "SYNTHETIC_DEMO: All source facts and demo policy checks are simulated locally.",
        }

    @router.post("/cases/{case_id}/decision-v3")
    def decide_case_v3(
        case_id: str,
        payload: DecisionV3Request,
        idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
        actor: ActorContext = Depends(get_actor_dep),
    ):
        if actor.role not in {Role.AGENT, Role.OPS_MANAGER, Role.QA_REVIEWER, Role.ADMIN}:
            raise HTTPException(status_code=403, detail="Only staff roles can approve or escalate cases.")
        conn = db()

        if idempotency_key:
            cached = conn.execute(
                "SELECT response_json FROM idempotency_keys WHERE idempotency_key = ? AND endpoint = ?",
                (idempotency_key, f"decision-v3:{case_id}"),
            ).fetchone()
            if cached:
                return json.loads(cached["response_json"])

        case_row = conn.execute("SELECT * FROM cases WHERE case_id = ?", (case_id,)).fetchone()
        if not case_row:
            raise HTTPException(status_code=404, detail="Case not found")

        current_ver = int(case_row["version"] or 1)
        if payload.expected_case_version is not None and payload.expected_case_version != current_ver:
            raise HTTPException(
                status_code=409,
                detail=f"Stale case version: expected {payload.expected_case_version}, actual {current_ver}. Refresh before deciding.",
            )

        rec_row = conn.execute("SELECT * FROM policy_recommendations WHERE case_id = ?", (case_id,)).fetchone()
        if not rec_row:
            raise HTTPException(status_code=400, detail="Generate recommendation before deciding.")

        if payload.action == DecisionAction.APPROVE and rec_row["required_approver"] == "QA_REVIEWER" and actor.role != Role.QA_REVIEWER:
            raise HTTPException(status_code=403, detail="QA_REVIEWER approval required for this case.")

        target_status = target_status_for_action(payload.action)
        try:
            validate_transition(case_row["status"], target_status)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        now_iso = datetime.now(timezone.utc).isoformat()
        final_reply = payload.edited_reply_text or rec_row["draft_reply"]
        new_ver = current_ver + 1

        conn.execute(
            "UPDATE cases SET status = ?, version = ?, updated_at_ist = ? WHERE case_id = ?",
            (target_status, new_ver, now_iso, case_id),
        )
        conn.execute(
            """
            INSERT INTO policy_decisions
            (case_id, ticket_id, action, previous_status, new_status, policy_id, policy_version,
             actor_role, actor_id, rationale, final_reply_text, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                case_id,
                rec_row["ticket_id"],
                payload.action.value,
                case_row["status"],
                target_status,
                rec_row["policy_id"],
                rec_row["policy_version"],
                actor.role.value,
                actor.actor_id,
                payload.rationale,
                final_reply,
                now_iso,
            ),
        )

        outbound_result = None
        if payload.send_reply and payload.action in {DecisionAction.APPROVE, DecisionAction.MODIFY, DecisionAction.RESOLVE}:
            adapter = SyntheticDemoAdapter(conn)
            outbound = adapter.send_customer_reply(
                case_id, case_row["customer_id"], final_reply, rec_row["draft_language"]
            )
            outbound_result = outbound.model_dump()
            conn.execute(
                """
                INSERT INTO customer_communications
                (case_id, direction, message_text, language_code, send_status, approved_by_role, approved_by_id, created_at)
                VALUES (?, 'OUTBOUND', ?, ?, ?, ?, ?, ?)
                """,
                (case_id, final_reply, rec_row["draft_language"], outbound.status, actor.role.value, actor.actor_id, now_iso),
            )

        record_audit_event(
            conn,
            entity_type="case",
            entity_id=case_id,
            action=f"DECISION_{payload.action.value}",
            actor_role=actor.role.value,
            actor_id=actor.actor_id,
            details={"new_status": target_status, "version": new_ver, "outbound": outbound_result},
        )
        resp = {
            "case_id": case_id,
            "previous_status": case_row["status"],
            "new_status": target_status,
            "version": new_ver,
            "outbound_result": outbound_result,
        }
        if idempotency_key:
            conn.execute(
                "INSERT OR REPLACE INTO idempotency_keys (idempotency_key, endpoint, response_status, response_json, created_at_utc) VALUES (?, ?, 200, ?, ?)",
                (idempotency_key, f"decision-v3:{case_id}", json.dumps(resp), now_iso),
            )
        conn.commit()
        return resp

    @router.get("/incidents")
    def list_incidents_v3(
        entity_type: Optional[str] = Query(default=None),
        severity: Optional[str] = Query(default=None),
        status: Optional[str] = Query(default=None),
        actor: ActorContext = Depends(get_actor_dep),
    ):
        if actor.role not in {Role.OPS_MANAGER, Role.QA_REVIEWER, Role.ADMIN}:
            raise HTTPException(status_code=403, detail="Only OPS_MANAGER or QA_REVIEWER can access incidents.")
        items = sync_and_list_incidents(db())
        if entity_type and entity_type != "ALL":
            items = [x for x in items if x["entity_type"] == entity_type]
        if severity and severity != "ALL":
            items = [x for x in items if x["severity"] == severity]
        if status and status != "ALL":
            items = [x for x in items if x["status"] == status]
        return items

    @router.post("/incidents/{incident_id}/assign")
    def assign_incident_v3(
        incident_id: str,
        payload: IncidentAssignRequest,
        actor: ActorContext = Depends(get_actor_dep),
    ):
        if actor.role not in {Role.OPS_MANAGER, Role.QA_REVIEWER, Role.ADMIN}:
            raise HTTPException(status_code=403, detail="Forbidden.")
        try:
            updated = assign_incident_owner(db(), incident_id, payload.owner_id, payload.owner_role)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        record_audit_event(
            db(),
            entity_type="incident",
            entity_id=incident_id,
            action="INCIDENT_ASSIGNED",
            actor_role=actor.role.value,
            actor_id=actor.actor_id,
            details={"owner_id": payload.owner_id, "owner_role": payload.owner_role},
        )
        return updated

    @router.post("/incidents/{incident_id}/investigation")
    def add_incident_investigation_note(
        incident_id: str,
        payload: IncidentNoteRequest,
        actor: ActorContext = Depends(get_actor_dep),
    ):
        if actor.role not in {Role.OPS_MANAGER, Role.QA_REVIEWER, Role.ADMIN}:
            raise HTTPException(status_code=403, detail="Forbidden.")
        try:
            updated = add_incident_note(db(), incident_id, payload.hypothesis, payload.evidence_notes)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        record_audit_event(
            db(),
            entity_type="incident",
            entity_id=incident_id,
            action="INCIDENT_NOTE_ADDED",
            actor_role=actor.role.value,
            actor_id=actor.actor_id,
            details={"hypothesis": payload.hypothesis},
        )
        return updated

    @router.post("/incidents/{incident_id}/disposition")
    def record_incident_disposition_v3(
        incident_id: str,
        payload: IncidentDispositionRequest,
        actor: ActorContext = Depends(get_actor_dep),
    ):
        if actor.role not in {Role.OPS_MANAGER, Role.QA_REVIEWER, Role.ADMIN}:
            raise HTTPException(status_code=403, detail="Forbidden.")
        try:
            updated = record_incident_disposition(
                db(), incident_id, payload.disposition, payload.evidence_notes, actor.actor_id
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        record_audit_event(
            db(),
            entity_type="incident",
            entity_id=incident_id,
            action="INCIDENT_DISPOSITION_RECORDED",
            actor_role=actor.role.value,
            actor_id=actor.actor_id,
            details={"disposition": payload.disposition, "is_human_authored": True},
        )
        return updated

    @router.get("/ops/metrics")
    def get_ops_metrics(actor: ActorContext = Depends(get_actor_dep)):
        if actor.role not in {Role.OPS_MANAGER, Role.QA_REVIEWER, Role.AGENT, Role.ADMIN}:
            raise HTTPException(status_code=403, detail="Forbidden.")
        conn = db()
        total_cases = conn.execute("SELECT COUNT(*) FROM cases").fetchone()[0]
        open_cases = conn.execute(
            "SELECT COUNT(*) FROM cases WHERE status NOT IN ('RESOLVED', 'CLOSED')"
        ).fetchone()[0]
        qa_escalations = conn.execute(
            "SELECT COUNT(*) FROM cases WHERE qa_escalated = 1 OR status = 'ESCALATED'"
        ).fetchone()[0]
        repeat_cases = conn.execute(
            "SELECT COUNT(DISTINCT case_id) FROM interactions WHERE is_repeat_contact = 1"
        ).fetchone()[0]
        repeat_rate = round((100.0 * repeat_cases) / total_cases, 2) if total_cases > 0 else 0.0

        incidents = sync_and_list_incidents(conn)
        active_alerts = sum(1 for i in incidents if i["severity"] == "HIGH" and i["status"] != "CLOSED")

        # Trend by date: unique cases vs total deliveries (exposure)
        trend_rows = conn.execute(
            """
            SELECT substr(o.scheduled_delivery_date, 1, 10) AS day,
                   COUNT(DISTINCT o.order_id) AS exposure_orders,
                   COUNT(DISTINCT c.case_id) AS unique_cases
            FROM orders o
            LEFT JOIN interactions i ON i.customer_provided_order_ref = o.order_id
            LEFT JOIN cases c ON c.case_id = i.case_id
            WHERE o.scheduled_delivery_date IS NOT NULL
            GROUP BY day
            ORDER BY day ASC
            LIMIT 30
            """
        ).fetchall()
        trends = []
        for r in trend_rows:
            exp = r["exposure_orders"] or 1
            uc = r["unique_cases"] or 0
            trends.append({
                "day": r["day"],
                "exposure": exp,
                "unique_cases": uc,
                "rate_per_1000": round((1000.0 * uc) / exp, 2),
            })

        return {
            "window": "All seeded & live synthetic records",
            "kpis": {
                "open_cases": {
                    "value": open_cases,
                    "denominator": total_cases,
                    "definition": "Cases not in RESOLVED or CLOSED status",
                },
                "urgent_qa_escalations": {
                    "value": qa_escalations,
                    "denominator": total_cases,
                    "definition": "Cases flagged for QA/Ops escalation",
                },
                "unresolved_backlog": {
                    "value": open_cases,
                    "denominator": total_cases,
                    "definition": "Total active unresolved cases",
                },
                "repeat_contact_rate_pct": {
                    "value": repeat_rate,
                    "denominator": total_cases,
                    "definition": "Unique cases with >1 customer interaction / total unique cases",
                },
                "active_incident_alerts": {
                    "value": active_alerts,
                    "denominator": len(incidents),
                    "definition": "Open HIGH-severity batch/route/rider clusters (>=5 cases, >=2.5x baseline)",
                },
            },
            "trends": trends,
            "note": "Synthetic demo metrics computed directly from SQLite.",
        }

    @router.get("/policy/versions")
    def list_policy_versions(actor: ActorContext = Depends(get_actor_dep)):
        if actor.role == Role.CUSTOMER:
            raise HTTPException(status_code=403, detail="Forbidden.")
        rows = db().execute("SELECT * FROM policy_versions ORDER BY created_at_utc DESC").fetchall()
        return [dict(r) for r in rows]

    @router.get("/policy/kb")
    def list_policy_kb():
        from .policy_kb import SIDS_FARM_POLICY_KB
        return {"kb_articles": SIDS_FARM_POLICY_KB, "demo_only": True}

    @router.get("/demo-video")
    def download_demo_video():
        video_path = Path(__file__).resolve().parent.parent.parent / "docs" / "ResolveIQ_SidsFarm_Demo.mp4"
        if not video_path.exists():
            raise HTTPException(status_code=404, detail="Demo video has not been rendered yet.")
        return FileResponse(
            str(video_path),
            media_type="video/mp4",
            filename="ResolveIQ_SidsFarm_Demo.mp4",
        )

    @router.get("/ops/export/incidents.csv")
    def export_incidents_csv(actor: ActorContext = Depends(get_actor_dep)):
        if actor.role not in {Role.OPS_MANAGER, Role.QA_REVIEWER, Role.ADMIN}:
            raise HTTPException(status_code=403, detail="Forbidden.")
        import csv
        import io
        from fastapi.responses import Response

        items = sync_and_list_incidents(db())
        buf = io.StringIO()
        cols = [
            "incident_id", "entity_type", "entity_id", "severity", "status",
            "unique_cases", "eligible_exposure", "observed_rate_per_1000",
            "ci_low", "ci_high", "baseline_rate_per_1000", "rate_ratio",
            "volume_status", "owner_id", "disposition", "disposition_by",
        ]
        writer = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(items)
        return Response(
            content=buf.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="resolveiq_incidents.csv"'},
        )

    @router.get("/ops/export/audit.json")
    def export_audit_json(actor: ActorContext = Depends(get_actor_dep)):
        if actor.role not in {Role.OPS_MANAGER, Role.QA_REVIEWER, Role.ADMIN}:
            raise HTTPException(status_code=403, detail="Forbidden.")
        from fastapi.responses import Response

        conn = db()
        payload = {
            "exported_at_utc": datetime.now(timezone.utc).isoformat(),
            "synthetic_demo_only": True,
            "incidents": sync_and_list_incidents(conn),
            "qa_conclusions": [dict(r) for r in conn.execute("SELECT * FROM qa_conclusions ORDER BY conclusion_id DESC").fetchall()],
            "audit_events": [dict(r) for r in conn.execute("SELECT * FROM audit_events ORDER BY event_id DESC LIMIT 200").fetchall()],
        }
        return Response(
            content=json.dumps(payload, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": 'attachment; filename="resolveiq_audit_export.json"'},
        )

    @router.get("/sessions")
    def list_sessions(
        customer_id: str = Query(...),
        actor: ActorContext = Depends(get_actor_dep),
    ):
        if actor.role == Role.CUSTOMER and actor.customer_id != customer_id:
            raise HTTPException(status_code=403, detail="Forbidden: cannot list another customer's sessions.")
        rows = db().execute(
            "SELECT * FROM chat_sessions WHERE customer_id = ? ORDER BY updated_at_utc DESC LIMIT 30",
            (customer_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    @router.post("/sessions")
    def create_session_endpoint(
        customer_id: str = Query(...),
        title: Optional[str] = Query(default="New Care Conversation"),
        actor: ActorContext = Depends(get_actor_dep),
    ):
        if actor.role == Role.CUSTOMER and actor.customer_id != customer_id:
            raise HTTPException(status_code=403, detail="Forbidden.")
        from .agentic_orchestrator import ensure_session
        return ensure_session(db(), customer_id=customer_id, title=title)

    @router.get("/sessions/{session_id}")
    def get_session_detail(
        session_id: str,
        actor: ActorContext = Depends(get_actor_dep),
    ):
        conn = db()
        sess = conn.execute(
            "SELECT * FROM chat_sessions WHERE session_id = ?", (session_id,)
        ).fetchone()
        if not sess:
            raise HTTPException(status_code=404, detail="Session not found")
        if actor.role == Role.CUSTOMER and sess["customer_id"] != actor.customer_id:
            raise HTTPException(status_code=403, detail="Forbidden: session belongs to another customer.")
        msgs = conn.execute(
            "SELECT * FROM chat_messages WHERE session_id = ? ORDER BY message_id ASC",
            (session_id,),
        ).fetchall()
        out_msgs = []
        for m in msgs:
            d = dict(m)
            d["meta"] = json.loads(d["meta_json"]) if d["meta_json"] else {}
            if d["attachment_id"]:
                tok, _ = sign_attachment_token(d["attachment_id"])
                d["attachment_url"] = f"/api/v1/attachments/{d['attachment_id']}?thumb=true&token={tok}"
            out_msgs.append(d)
        return {"session": dict(sess), "messages": out_msgs}

    @router.post("/customer/chat/stream")
    def stream_customer_chat(
        payload: CustomerChatStreamRequest,
        x_gemini_key: Optional[str] = Header(default=None, alias="X-Gemini-Key"),
    ):
        """Stream live agent tool checks (history, order, policy, remedy) followed by final payload."""
        from .agentic_orchestrator import iter_autonomous_intake_pipeline

        conn = db()
        exists = conn.execute(
            "SELECT 1 FROM customers WHERE customer_id = ?", (payload.customer_id,)
        ).fetchone()
        if not exists:
            raise HTTPException(status_code=404, detail=f"Customer {payload.customer_id} not found.")

        def _gen():
            for ev in iter_autonomous_intake_pipeline(
                conn=conn,
                customer_id=payload.customer_id,
                message=payload.message,
                order_id=payload.order_id,
                has_attachment=payload.has_attachment,
                image_base64=payload.image_base64,
                session_id=payload.session_id,
                gemini_key=x_gemini_key,
                pace_ms=max(0, min(payload.pace_ms, 500)),
            ):
                yield json.dumps(ev, ensure_ascii=False) + "\n"

        return StreamingResponse(
            _gen(),
            media_type="application/x-ndjson",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @router.get("/cases/{case_id}/agent-trace")
    def get_case_agent_trace(
        case_id: str,
        actor: ActorContext = Depends(get_actor_dep),
    ):
        if actor.role == Role.CUSTOMER:
            raise HTTPException(status_code=403, detail="Agent execution traces are internal only.")
        from .pattern_engine import analyze_patterns, build_staff_interpretation, humanize_product_name

        conn = db()
        runs = conn.execute(
            "SELECT * FROM agent_runs WHERE case_id = ? ORDER BY created_at_utc DESC",
            (case_id,),
        ).fetchall()
        snaps = conn.execute(
            "SELECT entity_type, entity_id, source_system, source_label, freshness_status, snapshot_hash, retrieved_at_utc FROM source_context_snapshots WHERE case_id = ? ORDER BY snapshot_id DESC",
            (case_id,),
        ).fetchall()
        remedies = [
            dict(rm)
            for rm in conn.execute(
                "SELECT * FROM simulated_remedies WHERE case_id = ? ORDER BY created_at_utc DESC",
                (case_id,),
            ).fetchall()
        ]

        stored_interp = None
        if runs and runs[0]["interpretation_json"]:
            try:
                stored_interp = json.loads(runs[0]["interpretation_json"])
            except Exception:
                stored_interp = None

        if stored_interp is None:
            case_row = conn.execute("SELECT * FROM cases WHERE case_id = ?", (case_id,)).fetchone()
            if case_row:
                u_row = conn.execute(
                    "SELECT * FROM understanding_outputs WHERE case_id = ? ORDER BY created_at DESC LIMIT 1",
                    (case_id,),
                ).fetchone()
                c_row = conn.execute(
                    "SELECT * FROM context_snapshots WHERE case_id = ? ORDER BY retrieved_at_utc DESC LIMIT 1",
                    (case_id,),
                ).fetchone()
                rec_row = conn.execute(
                    "SELECT * FROM policy_recommendations WHERE case_id = ? ORDER BY created_at DESC LIMIT 1",
                    (case_id,),
                ).fetchone()
                cat = (u_row["category"] if u_row else None) or case_row["predicted_category"] or "OTHER"
                pat = analyze_patterns(
                    conn,
                    customer_id=case_row["customer_id"],
                    category=cat,
                    order_id=c_row["order_id"] if c_row else None,
                    batch_id=c_row["batch_id"] if c_row else None,
                    route_id=c_row["route_id"] if c_row else None,
                    exclude_case_id=case_id,
                )
                missing_photo = False
                if rec_row and rec_row["missing_information_json"]:
                    missing_photo = "photo_evidence" in (json.loads(rec_row["missing_information_json"]) or [])
                stored_interp = build_staff_interpretation(
                    pattern=pat,
                    category=cat,
                    delivery_status=c_row["delivery_status"] if c_row else None,
                    product_label=humanize_product_name(
                        c_row["product_id"] if c_row else None,
                        c_row["product_name"] if c_row else None,
                    ),
                    order_id=c_row["order_id"] if c_row else None,
                    batch_id=c_row["batch_id"] if c_row else None,
                    has_food_safety=bool(u_row["food_safety_cue"]) if u_row else bool(case_row["qa_escalated"]),
                    has_missing_photo=missing_photo,
                    simulated_remedy=({**remedies[0], "executed": True} if remedies else None),
                )

        return {
            "case_id": case_id,
            "interpretation": stored_interp,
            "runs": [
                {
                    **dict(r),
                    "steps": json.loads(r["steps_json"] or "[]"),
                    "interpretation": json.loads(r["interpretation_json"]) if r["interpretation_json"] else None,
                }
                for r in runs
            ],
            "source_snapshots": [dict(s) for s in snaps],
            "simulated_remedies": remedies,
        }

    @router.get("/metrics/runtime")
    def get_runtime_metrics(actor: ActorContext = Depends(get_actor_dep)):
        if actor.role == Role.CUSTOMER:
            raise HTTPException(status_code=403, detail="Forbidden.")
        from .observability import runtime_metrics
        conn = db()
        return {
            "runtime": runtime_metrics.snapshot(),
            "storage": {
                "cases": conn.execute("SELECT COUNT(*) FROM cases").fetchone()[0],
                "interactions": conn.execute("SELECT COUNT(*) FROM interactions").fetchone()[0],
                "sessions": conn.execute("SELECT COUNT(*) FROM chat_sessions").fetchone()[0],
                "agent_runs": conn.execute("SELECT COUNT(*) FROM agent_runs").fetchone()[0],
                "qa_conclusions": conn.execute("SELECT COUNT(*) FROM qa_conclusions").fetchone()[0],
                "simulated_remedies": conn.execute("SELECT COUNT(*) FROM simulated_remedies").fetchone()[0],
            },
        }

    @router.get("/agent/autonomy-stats")
    def read_autonomy_stats(actor: ActorContext = Depends(get_actor_dep)):
        if actor.role == Role.CUSTOMER:
            raise HTTPException(status_code=403, detail="Forbidden.")
        from .autopilot_engine import get_autonomy_stats
        return get_autonomy_stats(db())

    @router.post("/agent/autopilot/sweep")
    def trigger_autopilot_sweep(
        max_cases: int = Query(default=500, ge=1, le=2500),
        actor: ActorContext = Depends(get_actor_dep),
    ):
        if actor.role not in {Role.AGENT, Role.OPS_MANAGER, Role.QA_REVIEWER, Role.ADMIN}:
            raise HTTPException(status_code=403, detail="Staff role required to run AI Autopilot.")
        from .autopilot_engine import run_autonomous_autopilot_sweep
        return run_autonomous_autopilot_sweep(db(), actor_id=actor.actor_id, max_cases=max_cases)

    @router.post("/cases/{case_id}/override")
    def supervisor_override_case(
        case_id: str,
        payload: OverrideCaseRequest,
        actor: ActorContext = Depends(get_actor_dep),
    ):
        if actor.role not in {Role.AGENT, Role.OPS_MANAGER, Role.QA_REVIEWER, Role.ADMIN}:
            raise HTTPException(status_code=403, detail="Only staff roles can override AI decisions.")
        if not payload.rationale or not payload.rationale.strip():
            raise HTTPException(status_code=400, detail="Supervisor override rationale is required.")
        conn = db()
        case_row = conn.execute("SELECT * FROM cases WHERE case_id = ?", (case_id,)).fetchone()
        if not case_row:
            raise HTTPException(status_code=404, detail="Case not found")
        cur_ver = int(case_row["version"] or 1)
        if payload.expected_case_version is not None and payload.expected_case_version != cur_ver:
            raise HTTPException(status_code=409, detail="Stale case version; refresh before overriding.")
        now_iso = datetime.now(timezone.utc).isoformat()
        new_ver = cur_ver + 1
        conn.execute(
            "UPDATE cases SET status = 'PENDING_APPROVAL', assigned_to = ?, version = ?, updated_at_ist = ? WHERE case_id = ?",
            (actor.actor_id, new_ver, now_iso, case_id),
        )
        record_audit_event(
            conn,
            entity_type="case",
            entity_id=case_id,
            action="AI_DECISION_OVERRIDDEN",
            actor_role=actor.role.value,
            actor_id=actor.actor_id,
            details={"previous_status": case_row["status"], "rationale": payload.rationale},
        )
        conn.commit()
        return {"case_id": case_id, "new_status": "PENDING_APPROVAL", "version": new_ver}

    @router.get("/benchmark/runs")
    def get_benchmark_runs(actor: ActorContext = Depends(get_actor_dep)):
        if actor.role == Role.CUSTOMER:
            raise HTTPException(status_code=403, detail="Forbidden.")
        report_path = Path(__file__).resolve().parent.parent.parent / "data" / "synthetic_v3" / "benchmark_report.json"
        if not report_path.exists():
            return {"status": "NOT_RUN_YET", "runs": []}
        return json.loads(report_path.read_text(encoding="utf-8"))

    app.include_router(router)
