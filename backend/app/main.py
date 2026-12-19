"""FastAPI application for ResolveIQ Phase 1 (Foundation & Trusted Data Plane)."""

from contextlib import asynccontextmanager
from datetime import datetime, timezone
import json
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .ai_gateway import analyze_complaint
from .context_resolver import resolve_context
from .db import (
    DEFAULT_DB_PATH,
    get_connection,
    ingest_interaction,
    record_audit_event,
    save_context_snapshot,
    save_recommendation,
    save_understanding,
    seed_synthetic_data,
)
from .incident_detector import create_capa, detect_cluster_signals
from .models import (
    ActorContext,
    AuditEventOut,
    CaseDetailOut,
    CaseSummaryOut,
    ClassifierPayload,
    InteractionIngestRequest,
    InteractionOut,
    PolicyRuleOut,
    Role,
)
from .pattern_engine import analyze_patterns
from .policy_engine import evaluate_policy
from .recommendation_service import build_recommendation
from .workflow import DecisionAction, target_status_for_action, validate_transition


class DecisionRequest(BaseModel):
    action: DecisionAction
    rationale: Optional[str] = None
    edited_reply_text: Optional[str] = None
    override_recommendation: Optional[str] = None


class CustomerEvidenceRequest(BaseModel):
    note_text: str
    attachment_ref: Optional[str] = None


class InvestigationUpdateRequest(BaseModel):
    status: str  # OPEN | IN_PROGRESS | CLOSED
    notes: str
    owner_id: Optional[str] = None


class CapaCreateRequest(BaseModel):
    entity_type: str
    entity_id: str
    containment_action: str
    corrective_action: str


class CapaUpdateRequest(BaseModel):
    status: str  # OPEN | IN_PROGRESS | VERIFIED_CLOSED
    effectiveness_notes: Optional[str] = None


class CreateCustomerRequest(BaseModel):
    display_name: str
    city: str
    area: str
    preferred_language: str = "en"
    product_id: str = "MILK_COW_1L"
    quantity: int = 2


class CustomerChatRequest(BaseModel):
    customer_id: str
    message: str
    order_id: Optional[str] = None
    has_attachment: bool = False
    image_base64: Optional[str] = None


def get_actor(
    x_role: Role = Header(default=Role.AGENT, alias="X-Role"),
    x_actor_id: str = Header(default="demo-user", alias="X-Actor-Id"),
    x_customer_id: Optional[str] = Header(default=None, alias="X-Customer-Id"),
) -> ActorContext:
    if x_role == Role.CUSTOMER and not x_customer_id:
        raise HTTPException(
            status_code=403,
            detail="Customer role requires X-Customer-Id header.",
        )
    return ActorContext(role=x_role, actor_id=x_actor_id, customer_id=x_customer_id)


def create_app(db_path=DEFAULT_DB_PATH) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        conn = get_connection(db_path)
        seed_synthetic_data(conn)
        app.state.db = conn
        try:
            yield
        finally:
            conn.close()

    app = FastAPI(
        title="ResolveIQ API",
        version="0.3.0",
        description="Customer Resolution & Operational Intelligence (Sid's Farm PS2 — Synthetic Demo)",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/v1/health")
    def health():
        conn = app.state.db
        cases_count = conn.execute("SELECT COUNT(*) FROM cases").fetchone()[0]
        interactions_count = conn.execute("SELECT COUNT(*) FROM interactions").fetchone()[0]
        return {
            "status": "ok",
            "synthetic_data_only": True,
            "cases": cases_count,
            "interactions": interactions_count,
        }

    @app.post("/api/v1/ingest")
    def ingest(
        payload: InteractionIngestRequest,
        actor: ActorContext = Depends(get_actor),
    ):
        conn = app.state.db
        case_id, created = ingest_interaction(
            conn, payload, actor_role=actor.role.value, actor_id=actor.actor_id
        )
        return {
            "ticket_id": payload.ticket_id,
            "case_id": case_id,
            "created": created,
            "idempotent_replay": not created,
        }

    @app.get("/api/v1/classifier-payload/{ticket_id}", response_model=ClassifierPayload)
    def get_classifier_payload(
        ticket_id: str,
        actor: ActorContext = Depends(get_actor),
    ):
        """Strict model-facing payload: never exposes customer, order, batch, or gold labels."""
        if actor.role == Role.CUSTOMER:
            raise HTTPException(status_code=403, detail="Customers cannot access internal classifier payloads.")
        row = app.state.db.execute(
            "SELECT ticket_id, complaint_text, has_attachment FROM interactions WHERE ticket_id = ?",
            (ticket_id,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Ticket not found.")
        return ClassifierPayload(
            ticket_id=row["ticket_id"],
            complaint_text=row["complaint_text"],
            has_attachment=bool(row["has_attachment"]),
        )

    @app.get("/api/v1/cases", response_model=list[CaseSummaryOut])
    def list_cases(
        limit: int = Query(default=50, ge=1, le=500),
        offset: int = Query(default=0, ge=0),
        city: Optional[str] = None,
        actor: ActorContext = Depends(get_actor),
    ):
        conn = app.state.db
        if actor.role == Role.ADMIN:
            raise HTTPException(status_code=403, detail="Admin role has no routine access to customer cases.")

        where_clauses = []
        params: list = []

        if actor.role == Role.CUSTOMER:
            where_clauses.append("c.customer_id = ?")
            params.append(actor.customer_id)

        if city:
            where_clauses.append("c.city = ?")
            params.append(city)

        where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
        sql = f"""
            SELECT
                c.case_id,
                c.customer_id,
                c.status,
                c.channel,
                c.city,
                c.created_at_ist,
                c.updated_at_ist,
                c.synthetic_record,
                COUNT(i.ticket_id) AS interaction_count,
                (
                    SELECT i2.ticket_id FROM interactions i2
                    WHERE i2.case_id = c.case_id
                    ORDER BY i2.contact_sequence DESC, i2.created_at_ist DESC
                    LIMIT 1
                ) AS latest_ticket_id,
                (
                    SELECT i2.complaint_text FROM interactions i2
                    WHERE i2.case_id = c.case_id
                    ORDER BY i2.contact_sequence DESC, i2.created_at_ist DESC
                    LIMIT 1
                ) AS latest_complaint_text
            FROM cases c
            JOIN interactions i ON i.case_id = c.case_id
            {where_sql}
            GROUP BY c.case_id
            ORDER BY c.updated_at_ist DESC
            LIMIT ? OFFSET ?
        """
        params.extend([limit, offset])
        rows = conn.execute(sql, params).fetchall()
        return [
            CaseSummaryOut(
                case_id=r["case_id"],
                customer_id=None if actor.role == Role.OPS_MANAGER else r["customer_id"],
                status=r["status"],
                channel=r["channel"],
                city=r["city"],
                interaction_count=r["interaction_count"],
                latest_ticket_id=r["latest_ticket_id"],
                latest_complaint_text=r["latest_complaint_text"],
                created_at_ist=r["created_at_ist"],
                updated_at_ist=r["updated_at_ist"],
                synthetic_record=bool(r["synthetic_record"]),
            )
            for r in rows
        ]

    @app.get("/api/v1/cases/{case_id}", response_model=CaseDetailOut)
    def get_case(
        case_id: str,
        actor: ActorContext = Depends(get_actor),
    ):
        if actor.role == Role.ADMIN:
            raise HTTPException(status_code=403, detail="Admin role has no routine access to customer cases.")

        conn = app.state.db
        c_row = conn.execute("SELECT * FROM cases WHERE case_id = ?", (case_id,)).fetchone()
        if not c_row:
            raise HTTPException(status_code=404, detail="Case not found.")

        if actor.role == Role.CUSTOMER and c_row["customer_id"] != actor.customer_id:
            raise HTTPException(status_code=403, detail="Access denied: cannot view another customer's case.")

        i_rows = conn.execute(
            """
            SELECT * FROM interactions
            WHERE case_id = ?
            ORDER BY contact_sequence ASC, created_at_ist ASC
            """,
            (case_id,),
        ).fetchall()

        interactions = [
            InteractionOut(
                ticket_id=r["ticket_id"],
                case_id=r["case_id"],
                parent_ticket_id=r["parent_ticket_id"],
                contact_sequence=r["contact_sequence"],
                is_repeat_contact=bool(r["is_repeat_contact"]),
                channel=r["channel"],
                city=r["city"],
                complaint_text=r["complaint_text"],
                created_at_ist=r["created_at_ist"],
                has_attachment=bool(r["has_attachment"]),
                attachment_id=r["attachment_id"],
                source_system=r["source_system"],
            )
            for r in i_rows
        ]

        latest = interactions[-1]
        summary = CaseSummaryOut(
            case_id=c_row["case_id"],
            customer_id=None if actor.role == Role.OPS_MANAGER else c_row["customer_id"],
            status=c_row["status"],
            channel=c_row["channel"],
            city=c_row["city"],
            interaction_count=len(interactions),
            latest_ticket_id=latest.ticket_id,
            latest_complaint_text=latest.complaint_text,
            created_at_ist=c_row["created_at_ist"],
            updated_at_ist=c_row["updated_at_ist"],
            synthetic_record=bool(c_row["synthetic_record"]),
        )

        approved_comms = [
            dict(r)
            for r in conn.execute(
                """
                SELECT comm_id, direction, message_text, language_code, send_status, created_at
                FROM customer_communications
                WHERE case_id = ?
                ORDER BY comm_id ASC
                """,
                (case_id,),
            ).fetchall()
        ]

        customer_safe_status = {
            "case_id": c_row["case_id"],
            "status": c_row["status"],
            "message": (
                approved_comms[-1]["message_text"]
                if approved_comms
                else "Your complaint has been received and is under review by our support team."
            ),
            "communications": approved_comms,
            "updated_at_ist": c_row["updated_at_ist"],
        }

        if actor.role == Role.CUSTOMER:
            return CaseDetailOut(
                case=summary,
                interactions=interactions,
                customer_safe_status=customer_safe_status,
                internal_notes=None,
                context_snapshot=None,
            )

        ctx_row = conn.execute(
            "SELECT * FROM context_snapshots WHERE ticket_id = ?",
            (latest.ticket_id,),
        ).fetchone()
        if not ctx_row:
            ctx_row = conn.execute(
                "SELECT * FROM mock_context_responses WHERE ticket_id = ?",
                (interactions[0].ticket_id,),
            ).fetchone()
        u_row = conn.execute(
            "SELECT * FROM understanding_outputs WHERE ticket_id = ?",
            (latest.ticket_id,),
        ).fetchone()
        rec_row = conn.execute(
            "SELECT * FROM policy_recommendations WHERE case_id = ?",
            (case_id,),
        ).fetchone()
        dec_rows = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM policy_decisions WHERE case_id = ? ORDER BY decision_id ASC",
                (case_id,),
            ).fetchall()
        ]
        pattern_obj = None
        if u_row:
            pattern_obj = analyze_patterns(
                conn,
                customer_id=c_row["customer_id"],
                category=u_row["category"],
                order_id=dict(ctx_row).get("order_id") if ctx_row else None,
                batch_id=dict(ctx_row).get("batch_id") if ctx_row else None,
                route_id=dict(ctx_row).get("route_id") if ctx_row else None,
            ).model_dump()
        notes_bundle = []
        if u_row or rec_row or dec_rows or pattern_obj:
            notes_bundle.append(
                {
                    "understanding": dict(u_row) if u_row else None,
                    "recommendation": dict(rec_row) if rec_row else None,
                    "decisions": dec_rows,
                    "pattern": pattern_obj,
                }
            )
        return CaseDetailOut(
            case=summary,
            interactions=interactions,
            customer_safe_status=customer_safe_status,
            internal_notes=notes_bundle,
            context_snapshot=dict(ctx_row) if ctx_row else None,
        )

    @app.post("/api/v1/cases/{case_id}/analyze")
    def analyze_case(
        case_id: str,
        actor: ActorContext = Depends(get_actor),
    ):
        """Run Phase 2 Understanding (strict ClassifierPayload) + Context Resolution."""
        if actor.role not in {Role.AGENT, Role.OPS_MANAGER, Role.QA_REVIEWER}:
            raise HTTPException(status_code=403, detail="Only support/ops/QA roles can trigger analysis.")

        conn = app.state.db
        inter = conn.execute(
            """
            SELECT ticket_id, complaint_text, has_attachment
            FROM interactions
            WHERE case_id = ?
            ORDER BY contact_sequence DESC, created_at_ist DESC
            LIMIT 1
            """,
            (case_id,),
        ).fetchone()
        if not inter:
            raise HTTPException(status_code=404, detail="Case not found.")

        # Strict boundary: only ticket_id, complaint_text, has_attachment cross into AI gateway
        clf_payload = ClassifierPayload(
            ticket_id=inter["ticket_id"],
            complaint_text=inter["complaint_text"],
            has_attachment=bool(inter["has_attachment"]),
        )
        understanding = analyze_complaint(clf_payload)
        save_understanding(conn, case_id, understanding)

        context = resolve_context(
            conn,
            ticket_id=inter["ticket_id"],
            extracted_order_ref=understanding.extracted_order_ref,
        )
        save_context_snapshot(conn, context)

        record_audit_event(
            conn,
            entity_type="case",
            entity_id=case_id,
            action="ANALYZED_PHASE2",
            actor_role=actor.role.value,
            actor_id=actor.actor_id,
            details={
                "ticket_id": inter["ticket_id"],
                "category": understanding.category,
                "language_code": understanding.language_code,
                "food_safety_cue": understanding.food_safety_cue,
                "match_status": context.match_status,
                "model_provider": understanding.model_provider,
            },
        )
        conn.commit()
        return {
            "case_id": case_id,
            "understanding": understanding.model_dump(),
            "context": context.model_dump(),
        }

    @app.post("/api/v1/cases/{case_id}/recommend")
    def recommend_case(
        case_id: str,
        actor: ActorContext = Depends(get_actor),
    ):
        """Run Phase 2+3 pipeline: Understanding -> Context -> Deterministic Policy -> Draft Reply."""
        if actor.role not in {Role.AGENT, Role.OPS_MANAGER, Role.QA_REVIEWER}:
            raise HTTPException(status_code=403, detail="Only support/ops/QA roles can generate recommendations.")

        conn = app.state.db
        case_row = conn.execute("SELECT * FROM cases WHERE case_id = ?", (case_id,)).fetchone()
        if not case_row:
            raise HTTPException(status_code=404, detail="Case not found.")

        inter = conn.execute(
            """
            SELECT ticket_id, complaint_text, has_attachment
            FROM interactions
            WHERE case_id = ?
            ORDER BY contact_sequence DESC, created_at_ist DESC
            LIMIT 1
            """,
            (case_id,),
        ).fetchone()

        clf_payload = ClassifierPayload(
            ticket_id=inter["ticket_id"],
            complaint_text=inter["complaint_text"],
            has_attachment=bool(inter["has_attachment"]),
        )
        understanding = analyze_complaint(clf_payload)
        save_understanding(conn, case_id, understanding)

        context = resolve_context(
            conn,
            ticket_id=inter["ticket_id"],
            extracted_order_ref=understanding.extracted_order_ref,
        )
        save_context_snapshot(conn, context)

        policy = evaluate_policy(
            conn,
            understanding=understanding,
            context=context,
            has_attachment=bool(inter["has_attachment"]),
        )
        bundle = build_recommendation(case_id, understanding, context, policy)
        save_recommendation(conn, bundle)

        next_status = "PENDING_APPROVAL"
        if case_row["status"] in {"NEW", "OPEN", "ANALYZED", "CONTEXT_VERIFIED", "RECOMMENDED"}:
            conn.execute(
                "UPDATE cases SET status = ?, updated_at_ist = ? WHERE case_id = ?",
                (next_status, datetime.now(timezone.utc).isoformat(), case_id),
            )

        record_audit_event(
            conn,
            entity_type="case",
            entity_id=case_id,
            action="RECOMMENDED_PHASE3",
            actor_role=actor.role.value,
            actor_id=actor.actor_id,
            details={
                "recommendation": policy.recommendation,
                "policy_id": policy.policy_id,
                "policy_version": policy.policy_version,
                "required_approver": policy.required_approver,
            },
        )
        conn.commit()
        return bundle.model_dump()

    @app.post("/api/v1/cases/{case_id}/decide")
    def decide_case(
        case_id: str,
        req: DecisionRequest,
        actor: ActorContext = Depends(get_actor),
    ):
        """Human approval/modification/rejection/escalation with strict RBAC and state validation."""
        if actor.role in {Role.CUSTOMER, Role.ADMIN}:
            raise HTTPException(
                status_code=403,
                detail="Customers and Administrators cannot approve or execute business decisions.",
            )

        conn = app.state.db
        case_row = conn.execute("SELECT * FROM cases WHERE case_id = ?", (case_id,)).fetchone()
        if not case_row:
            raise HTTPException(status_code=404, detail="Case not found.")

        rec_row = conn.execute(
            "SELECT * FROM policy_recommendations WHERE case_id = ?", (case_id,)
        ).fetchone()
        if not rec_row and req.action not in {DecisionAction.ESCALATE_QA, DecisionAction.ESCALATE_OPS}:
            raise HTTPException(
                status_code=400,
                detail="Generate a policy recommendation (/recommend) before deciding.",
            )

        if req.action == DecisionAction.REJECT and not (req.rationale and req.rationale.strip()):
            raise HTTPException(status_code=400, detail="Rejection requires a rationale.")

        # QA-only disposition enforcement for food-safety / QA-required items
        if rec_row and rec_row["required_approver"] == "QA_REVIEWER":
            if req.action in {DecisionAction.APPROVE, DecisionAction.MODIFY, DecisionAction.REJECT} and actor.role != Role.QA_REVIEWER:
                raise HTTPException(
                    status_code=403,
                    detail="QA-required quality/food-safety disposition can only be approved/rejected by QA_REVIEWER; agents must escalate to QA.",
                )

        current_status = case_row["status"]
        target_status = target_status_for_action(req.action)

        # Prevent duplicate approvals or invalid transitions
        try:
            validate_transition(current_status, target_status)
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc))

        now_iso = datetime.now(timezone.utc).isoformat()
        ticket_id = rec_row["ticket_id"] if rec_row else "UNKNOWN"
        policy_id = rec_row["policy_id"] if rec_row else "NONE"
        policy_version = rec_row["policy_version"] if rec_row else "demo-v1"
        final_reply = req.edited_reply_text or (rec_row["draft_reply"] if rec_row else None)
        escalation_target = (
            "QA" if req.action == DecisionAction.ESCALATE_QA else ("OPS" if req.action == DecisionAction.ESCALATE_OPS else None)
        )

        conn.execute(
            """
            INSERT INTO policy_decisions (
                case_id, ticket_id, action, previous_status, new_status,
                policy_id, policy_version, actor_role, actor_id,
                rationale, final_reply_text, escalation_target, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                case_id,
                ticket_id,
                req.action.value,
                current_status,
                target_status,
                policy_id,
                policy_version,
                actor.role.value,
                actor.actor_id,
                req.rationale,
                final_reply,
                escalation_target,
                now_iso,
            ),
        )

        conn.execute(
            "UPDATE cases SET status = ?, updated_at_ist = ? WHERE case_id = ?",
            (target_status, now_iso, case_id),
        )

        if req.action in {DecisionAction.APPROVE, DecisionAction.MODIFY} and final_reply:
            conn.execute(
                """
                INSERT INTO customer_communications (
                    case_id, direction, message_text, language_code,
                    send_status, approved_by_role, approved_by_id, created_at
                ) VALUES (?, 'OUTBOUND', ?, ?, 'RECORDED_FOR_DISPATCH_DEMO', ?, ?, ?)
                """,
                (
                    case_id,
                    final_reply,
                    rec_row["draft_language"] if rec_row else "en",
                    actor.role.value,
                    actor.actor_id,
                    now_iso,
                ),
            )

        if req.action in {DecisionAction.ESCALATE_QA, DecisionAction.ESCALATE_OPS}:
            ctx = conn.execute(
                "SELECT batch_id, route_id FROM context_snapshots WHERE case_id = ? LIMIT 1",
                (case_id,),
            ).fetchone()
            queue_type = "QA_INVESTIGATION" if req.action == DecisionAction.ESCALATE_QA else "OPS_DELIVERY_EXCEPTION"
            owner_role = "qa_reviewer" if req.action == DecisionAction.ESCALATE_QA else "ops_manager"
            conn.execute(
                """
                INSERT INTO investigations (
                    case_id, queue_type, owner_role, status, notes, batch_id, route_id, created_at, updated_at
                ) VALUES (?, ?, ?, 'OPEN', ?, ?, ?, ?, ?)
                """,
                (
                    case_id,
                    queue_type,
                    owner_role,
                    req.rationale or "Escalated for specialist review.",
                    ctx["batch_id"] if ctx else None,
                    ctx["route_id"] if ctx else None,
                    now_iso,
                    now_iso,
                ),
            )

        record_audit_event(
            conn,
            entity_type="decision",
            entity_id=case_id,
            action=f"DECISION_{req.action.value}",
            actor_role=actor.role.value,
            actor_id=actor.actor_id,
            details={
                "previous_status": current_status,
                "new_status": target_status,
                "policy_id": policy_id,
                "policy_version": policy_version,
                "escalation_target": escalation_target,
            },
        )
        conn.commit()
        return {
            "case_id": case_id,
            "previous_status": current_status,
            "new_status": target_status,
            "action": req.action.value,
            "reply_recorded": req.action in {DecisionAction.APPROVE, DecisionAction.MODIFY} and bool(final_reply),
        }

    @app.post("/api/v1/cases/{case_id}/evidence")
    def submit_customer_evidence(
        case_id: str,
        req: CustomerEvidenceRequest,
        actor: ActorContext = Depends(get_actor),
    ):
        """Allow customer (on own case) to add follow-up evidence."""
        conn = app.state.db
        case_row = conn.execute("SELECT * FROM cases WHERE case_id = ?", (case_id,)).fetchone()
        if not case_row:
            raise HTTPException(status_code=404, detail="Case not found.")
        if actor.role == Role.CUSTOMER and case_row["customer_id"] != actor.customer_id:
            raise HTTPException(status_code=403, detail="Access denied: cannot update another customer's case.")

        now_iso = datetime.now(timezone.utc).isoformat()
        conn.execute(
            """
            INSERT INTO customer_communications (
                case_id, direction, message_text, language_code, send_status, approved_by_role, approved_by_id, created_at
            ) VALUES (?, 'INBOUND_EVIDENCE', ?, 'en', 'RECEIVED', ?, ?, ?)
            """,
            (
                case_id,
                f"{req.note_text}" + (f" [Attachment: {req.attachment_ref}]" if req.attachment_ref else ""),
                actor.role.value,
                actor.actor_id,
                now_iso,
            ),
        )
        record_audit_event(
            conn,
            entity_type="case",
            entity_id=case_id,
            action="CUSTOMER_EVIDENCE_ADDED",
            actor_role=actor.role.value,
            actor_id=actor.actor_id,
            details={"has_attachment_ref": bool(req.attachment_ref)},
        )
        conn.commit()
        return {"case_id": case_id, "status": "evidence_recorded"}

    @app.get("/api/v1/ops/escalations")
    def list_ops_escalations(actor: ActorContext = Depends(get_actor)):
        """Operations & QA escalation queue with verified batch/route context and masked PII."""
        if actor.role not in {Role.OPS_MANAGER, Role.QA_REVIEWER}:
            raise HTTPException(status_code=403, detail="Only Operations Manager or QA Reviewer can access escalations.")
        rows = app.state.db.execute(
            """
            SELECT inv.*, c.status AS case_status, c.city, c.channel,
                   ctx.order_id, ctx.product_id, ctx.batch_id AS ctx_batch_id,
                   ctx.route_id AS ctx_route_id, ctx.delivery_status,
                   u.category, u.urgency, u.food_safety_cue
            FROM investigations inv
            JOIN cases c ON c.case_id = inv.case_id
            LEFT JOIN context_snapshots ctx ON ctx.case_id = inv.case_id
            LEFT JOIN understanding_outputs u ON u.case_id = inv.case_id
            ORDER BY inv.investigation_id DESC
            """
        ).fetchall()
        return [dict(r) for r in rows]

    @app.post("/api/v1/ops/investigations/{investigation_id}")
    def update_investigation(
        investigation_id: int,
        req: InvestigationUpdateRequest,
        actor: ActorContext = Depends(get_actor),
    ):
        if actor.role not in {Role.OPS_MANAGER, Role.QA_REVIEWER}:
            raise HTTPException(status_code=403, detail="Only Operations Manager or QA Reviewer can update investigations.")
        conn = app.state.db
        inv = conn.execute(
            "SELECT * FROM investigations WHERE investigation_id = ?", (investigation_id,)
        ).fetchone()
        if not inv:
            raise HTTPException(status_code=404, detail="Investigation not found.")
        if inv["queue_type"] == "QA_INVESTIGATION" and req.status == "CLOSED" and actor.role != Role.QA_REVIEWER:
            raise HTTPException(status_code=403, detail="Only QA_REVIEWER can close a QA investigation.")

        now_iso = datetime.now(timezone.utc).isoformat()
        conn.execute(
            """
            UPDATE investigations
            SET status = ?, notes = ?, owner_id = COALESCE(?, owner_id), updated_at = ?
            WHERE investigation_id = ?
            """,
            (req.status, req.notes, req.owner_id or actor.actor_id, now_iso, investigation_id),
        )
        record_audit_event(
            conn,
            entity_type="investigation",
            entity_id=str(investigation_id),
            action="INVESTIGATION_UPDATED",
            actor_role=actor.role.value,
            actor_id=actor.actor_id,
            details={"status": req.status, "case_id": inv["case_id"]},
        )
        conn.commit()
        return {"investigation_id": investigation_id, "status": req.status}

    @app.get("/api/v1/ops/signals")
    def list_ops_signals(actor: ActorContext = Depends(get_actor)):
        """Exposure-normalized batch/route/rider cluster signals (no causal/blame claims)."""
        if actor.role not in {Role.OPS_MANAGER, Role.QA_REVIEWER}:
            raise HTTPException(status_code=403, detail="Only Operations Manager or QA Reviewer can view operational signals.")
        signals = detect_cluster_signals(app.state.db)
        return [s.model_dump() for s in signals]

    @app.get("/api/v1/ops/capa")
    def list_capa(actor: ActorContext = Depends(get_actor)):
        if actor.role not in {Role.OPS_MANAGER, Role.QA_REVIEWER}:
            raise HTTPException(status_code=403, detail="Only Operations Manager or QA Reviewer can view CAPA actions.")
        rows = app.state.db.execute("SELECT * FROM capa_actions ORDER BY capa_id DESC").fetchall()
        return [dict(r) for r in rows]

    @app.post("/api/v1/ops/capa")
    def open_capa(req: CapaCreateRequest, actor: ActorContext = Depends(get_actor)):
        if actor.role not in {Role.OPS_MANAGER, Role.QA_REVIEWER}:
            raise HTTPException(status_code=403, detail="Only Operations Manager or QA Reviewer can open CAPA.")
        conn = app.state.db
        capa = create_capa(
            conn,
            entity_type=req.entity_type,
            entity_id=req.entity_id,
            containment_action=req.containment_action,
            corrective_action=req.corrective_action,
            owner_role=actor.role.value,
            owner_id=actor.actor_id,
        )
        record_audit_event(
            conn,
            entity_type="capa",
            entity_id=str(capa["capa_id"]),
            action="CAPA_CREATED",
            actor_role=actor.role.value,
            actor_id=actor.actor_id,
            details={"entity_type": req.entity_type, "entity_id": req.entity_id},
        )
        conn.commit()
        return capa

    @app.post("/api/v1/ops/capa/{capa_id}")
    def update_capa(capa_id: int, req: CapaUpdateRequest, actor: ActorContext = Depends(get_actor)):
        if actor.role not in {Role.OPS_MANAGER, Role.QA_REVIEWER}:
            raise HTTPException(status_code=403, detail="Forbidden.")
        conn = app.state.db
        row = conn.execute("SELECT * FROM capa_actions WHERE capa_id = ?", (capa_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="CAPA not found.")

        if req.status == "VERIFIED_CLOSED":
            if actor.role != Role.QA_REVIEWER:
                raise HTTPException(status_code=403, detail="Only QA_REVIEWER can verify and close a CAPA.")
            if not (req.effectiveness_notes and req.effectiveness_notes.strip()):
                raise HTTPException(status_code=400, detail="CAPA closure requires effectiveness verification evidence/notes.")

        now_iso = datetime.now(timezone.utc).isoformat()
        conn.execute(
            """
            UPDATE capa_actions
            SET status = ?,
                effectiveness_notes = COALESCE(?, effectiveness_notes),
                verified_by = CASE WHEN ? = 'VERIFIED_CLOSED' THEN ? ELSE verified_by END,
                updated_at = ?
            WHERE capa_id = ?
            """,
            (req.status, req.effectiveness_notes, req.status, actor.actor_id, now_iso, capa_id),
        )
        record_audit_event(
            conn,
            entity_type="capa",
            entity_id=str(capa_id),
            action="CAPA_UPDATED",
            actor_role=actor.role.value,
            actor_id=actor.actor_id,
            details={"status": req.status},
        )
        conn.commit()
        return dict(conn.execute("SELECT * FROM capa_actions WHERE capa_id = ?", (capa_id,)).fetchone())

    @app.get("/api/v1/customers")
    def list_customers(limit: int = Query(default=40, ge=1, le=250)):
        """List customer accounts (demo scenario personas first) with area & counts."""
        rows = app.state.db.execute(
            """
            SELECT cu.*,
                   (SELECT COUNT(*) FROM orders o WHERE o.customer_id = cu.customer_id) AS order_count,
                   (SELECT COUNT(*) FROM cases c WHERE c.customer_id = cu.customer_id) AS case_count
            FROM customers cu
            ORDER BY CASE WHEN cu.customer_id LIKE 'CUST-DEMO-%' THEN 0 ELSE 1 END, cu.customer_id
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]

    @app.post("/api/v1/customers")
    def create_customer(req: CreateCustomerRequest):
        """Create a new synthetic customer account with stored area and an initial Sid's Farm order."""
        conn = app.state.db
        ts = int(datetime.now(timezone.utc).timestamp() * 1000) % 1000000
        cid = f"CUST-NEW-{ts}"
        oid = f"ORD-NEW-{ts}"
        route_map = {
            "Hyderabad": "RTE-HYD-01",
            "Bengaluru": "RTE-BEN-01",
            "Pune": "RTE-PUN-01",
            "Vijayawada": "RTE-VIJ-01",
        }
        route_id = route_map.get(req.city, "RTE-HYD-01")
        now_ist = datetime.now(timezone.utc).isoformat()
        today = now_ist[:10]

        conn.execute(
            """INSERT INTO customers
            (customer_id, display_name, phone_masked, email, city, area, default_route_id, preferred_language, customer_segment, synthetic_record)
            VALUES (?, ?, '+91-9XXXX-XX8888', ?, ?, ?, ?, ?, 'subscriber', 1)""",
            (cid, req.display_name, f"{cid.lower()}@demo.invalid", req.city, req.area, route_id, req.preferred_language),
        )
        conn.execute(
            """INSERT INTO orders
            (order_id, customer_id, city, sales_channel, order_created_at_ist, scheduled_delivery_date, order_status, invoice_ref, currency, synthetic_record)
            VALUES (?, ?, ?, 'sid_app', ?, ?, 'FULFILLED', ?, 'INR', 1)""",
            (oid, cid, req.city, now_ist, today, f"INV-{ts}"),
        )
        conn.execute(
            """INSERT INTO order_items
            (order_item_id, order_id, product_id, quantity_ordered, batch_id, unit_price_inr, synthetic_record)
            VALUES (?, ?, ?, ?, 'BAT-0001', 72.0, 1)""",
            (f"OI-{ts}", oid, req.product_id, req.quantity),
        )
        conn.execute(
            """INSERT INTO deliveries
            (delivery_id, order_id, city, route_id, rider_id, delivery_status, promised_window_start_ist, promised_window_end_ist, pod_timestamp_ist, proof_of_delivery_ref, synthetic_record)
            VALUES (?, ?, ?, ?, 'RDR-HYD-01', 'DELIVERED', ?, ?, ?, ?, 1)""",
            (f"DLV-{ts}", oid, req.city, route_id, f"{today}T05:00:00+05:30", f"{today}T07:30:00+05:30", f"{today}T06:40:00+05:30", f"POD-{oid}"),
        )
        record_audit_event(
            conn,
            entity_type="customer",
            entity_id=cid,
            action="CUSTOMER_CREATED",
            actor_role="customer",
            actor_id=cid,
            details={"city": req.city, "area": req.area, "initial_order": oid},
        )
        conn.commit()
        return {
            "customer_id": cid,
            "display_name": req.display_name,
            "city": req.city,
            "area": req.area,
            "default_route_id": route_id,
            "initial_order_id": oid,
        }

    @app.get("/api/v1/customers/{customer_id}/360")
    def get_customer_360(customer_id: str):
        """Return Customer 360: profile, stored area, orders, and prior complaint history."""
        conn = app.state.db
        cust = conn.execute("SELECT * FROM customers WHERE customer_id = ?", (customer_id,)).fetchone()
        if not cust:
            raise HTTPException(status_code=404, detail="Customer not found.")

        orders = [
            dict(r)
            for r in conn.execute(
                """
                SELECT o.order_id, o.scheduled_delivery_date, o.order_status, o.sales_channel,
                       oi.product_id, oi.quantity_ordered, oi.batch_id,
                       d.delivery_status, d.route_id, d.rider_id
                FROM orders o
                LEFT JOIN order_items oi ON oi.order_id = o.order_id
                LEFT JOIN deliveries d ON d.order_id = o.order_id
                WHERE o.customer_id = ?
                ORDER BY o.scheduled_delivery_date DESC
                """,
                (customer_id,),
            ).fetchall()
        ]
        prior_cases = [
            dict(r)
            for r in conn.execute(
                """
                SELECT c.case_id, c.status, c.channel, c.created_at_ist,
                       (SELECT complaint_text FROM interactions i WHERE i.case_id = c.case_id ORDER BY contact_sequence DESC LIMIT 1) AS latest_text,
                       u.category, u.language_code,
                       pr.recommendation
                FROM cases c
                LEFT JOIN understanding_outputs u ON u.case_id = c.case_id
                LEFT JOIN policy_recommendations pr ON pr.case_id = c.case_id
                WHERE c.customer_id = ?
                ORDER BY c.updated_at_ist DESC
                """,
                (customer_id,),
            ).fetchall()
        ]
        return {
            "customer": dict(cust),
            "orders": orders,
            "prior_cases": prior_cases,
        }

    @app.post("/api/v1/customer/chat")
    def customer_ai_chat(
        req: CustomerChatRequest,
        x_gemini_key: Optional[str] = Header(default=None, alias="X-Gemini-Key"),
    ):
        """Autonomous Customer AI Concierge: reads old orders & complaints, detects area/account patterns, and resolves or escalates."""
        conn = app.state.db
        cust = conn.execute("SELECT * FROM customers WHERE customer_id = ?", (req.customer_id,)).fetchone()
        if not cust:
            raise HTTPException(status_code=404, detail="Customer not found.")

        # Default to customer's latest order if not specified
        order_ref = req.order_id
        if not order_ref:
            latest_ord = conn.execute(
                "SELECT order_id FROM orders WHERE customer_id = ? ORDER BY scheduled_delivery_date DESC LIMIT 1",
                (req.customer_id,),
            ).fetchone()
            if latest_ord:
                order_ref = latest_ord["order_id"]

        ts = int(datetime.now(timezone.utc).timestamp() * 1000) % 10000000
        tid = f"TKT-CHAT-{ts}"
        cid = f"CASE-CHAT-{ts}"
        now_iso = datetime.now(timezone.utc).isoformat()

        ingest_interaction(
            conn,
            InteractionIngestRequest(
                ticket_id=tid,
                case_id=cid,
                customer_provided_order_ref=order_ref,
                channel="sid_app",
                city=cust["city"],
                complaint_text=req.message,
                created_at_ist=now_iso,
                has_attachment=req.has_attachment or bool(req.image_base64),
                customer_id=req.customer_id,
            ),
            actor_role="customer",
            actor_id=req.customer_id,
        )

        # Strict classifier payload boundary + secure image validation/EXIF strip
        img_bytes = None
        stored_attachment = None
        if req.image_base64:
            from .attachments import decode_base64_image, process_and_store_image
            try:
                img_bytes = decode_base64_image(req.image_base64)
                stored_attachment = process_and_store_image(
                    conn, img_bytes, original_filename="customer_upload.png", case_id=cid, ticket_id=tid
                )
            except Exception as exc:
                raise HTTPException(status_code=400, detail=f"Invalid image attachment: {exc}") from exc

        understanding = analyze_complaint(
            ClassifierPayload(
                ticket_id=tid,
                complaint_text=req.message,
                has_attachment=req.has_attachment or bool(img_bytes),
            ),
            image_bytes=img_bytes,
            api_key_override=x_gemini_key,
        )
        save_understanding(conn, cid, understanding)
        conn.execute(
            "UPDATE cases SET urgency = ?, predicted_category = ?, language_code = ?, qa_escalated = ? WHERE case_id = ?",
            (
                understanding.urgency,
                understanding.category,
                understanding.language_code,
                1 if understanding.food_safety_cue else 0,
                cid,
            ),
        )

        context = resolve_context(conn, ticket_id=tid, extracted_order_ref=understanding.extracted_order_ref)
        save_context_snapshot(conn, context)

        # Analyze customer history + area peer patterns BEFORE deciding autonomous vs escalate
        pattern = analyze_patterns(
            conn,
            customer_id=req.customer_id,
            category=understanding.category,
            order_id=context.order_id,
            batch_id=context.batch_id,
            route_id=context.route_id or cust["default_route_id"],
            exclude_case_id=cid,
        )

        policy = evaluate_policy(
            conn,
            understanding=understanding,
            context=context,
            has_attachment=req.has_attachment or bool(img_bytes),
        )
        bundle = build_recommendation(cid, understanding, context, policy)
        save_recommendation(conn, bundle)

        if pattern.autonomous_resolution and pattern.recommended_bot_reply:
            bot_reply = pattern.recommended_bot_reply
            conn.execute(
                "UPDATE cases SET status = 'RESOLVED', updated_at_ist = ? WHERE case_id = ?",
                (now_iso, cid),
            )
            conn.execute(
                """INSERT INTO customer_communications
                (case_id, direction, message_text, language_code, send_status, approved_by_role, approved_by_id, created_at)
                VALUES (?, 'OUTBOUND', ?, ?, 'AUTONOMOUS_BOT_RESOLVED', 'ai_concierge', ?, ?)""",
                (cid, bot_reply, understanding.language_code, understanding.model_provider, now_iso),
            )
            final_status = "RESOLVED"
        else:
            # Escalate to Agent, Ops Manager, or QA Reviewer
            if pattern.escalation_target in {"OPS_MANAGER", "QA_REVIEWER"}:
                final_status = "ESCALATED"
                q_type = "QA_INVESTIGATION" if pattern.escalation_target == "QA_REVIEWER" else "OPS_DELIVERY_EXCEPTION"
                o_role = "qa_reviewer" if pattern.escalation_target == "QA_REVIEWER" else "ops_manager"
                conn.execute(
                    """INSERT INTO investigations
                    (case_id, queue_type, owner_role, status, notes, batch_id, route_id, created_at, updated_at)
                    VALUES (?, ?, ?, 'OPEN', ?, ?, ?, ?, ?)""",
                    (cid, q_type, o_role, pattern.explanation, context.batch_id, context.route_id or cust["default_route_id"], now_iso, now_iso),
                )
            else:
                final_status = "PENDING_APPROVAL"

            conn.execute(
                "UPDATE cases SET status = ?, updated_at_ist = ? WHERE case_id = ?",
                (final_status, now_iso, cid),
            )
            bot_reply = (
                f"I've logged {cid} against order {context.order_id or 'pending verification'} "
                f"({pattern.area}). Because this requires specialist verification "
                f"({pattern.pattern_verdict.replace('_', ' ').lower()}), I've routed it directly to our "
                f"{pattern.escalation_target.replace('_', ' ').title()} team with your order & history."
            )
            conn.execute(
                """INSERT INTO customer_communications
                (case_id, direction, message_text, language_code, send_status, approved_by_role, approved_by_id, created_at)
                VALUES (?, 'OUTBOUND', ?, ?, 'BOT_ESCALATION_NOTICE', 'ai_concierge', ?, ?)""",
                (cid, bot_reply, understanding.language_code, understanding.model_provider, now_iso),
            )

        record_audit_event(
            conn,
            entity_type="case",
            entity_id=cid,
            action="AI_CONCIERGE_TRIAGED",
            actor_role="ai_concierge",
            actor_id=understanding.model_provider,
            details={
                "pattern_verdict": pattern.pattern_verdict,
                "autonomous_resolution": pattern.autonomous_resolution,
                "escalation_target": pattern.escalation_target,
                "area": pattern.area,
            },
        )
        conn.commit()
        return {
            "case_id": cid,
            "ticket_id": tid,
            "status": final_status,
            "bot_reply": bot_reply,
            "understanding": understanding.model_dump(),
            "context": context.model_dump(),
            "pattern": pattern.model_dump(),
            "policy": policy.model_dump(),
        }

    @app.get("/api/v1/ops/area-patterns")
    def list_area_patterns(actor: ActorContext = Depends(get_actor)):
        """Aggregate complaints by customer area & category for Operations/Agent pattern radar."""
        if actor.role not in {Role.AGENT, Role.OPS_MANAGER, Role.QA_REVIEWER}:
            raise HTTPException(status_code=403, detail="Forbidden.")
        rows = app.state.db.execute(
            """
            SELECT cu.city, cu.area, cu.default_route_id AS route_id,
                   COALESCE(u.category, 'UNCLASSIFIED') AS category,
                   COUNT(DISTINCT c.case_id) AS unique_cases,
                   COUNT(DISTINCT c.customer_id) AS distinct_customers
            FROM cases c
            JOIN customers cu ON cu.customer_id = c.customer_id
            LEFT JOIN understanding_outputs u ON u.case_id = c.case_id
            GROUP BY cu.city, cu.area, cu.default_route_id, COALESCE(u.category, 'UNCLASSIFIED')
            HAVING unique_cases >= 2
            ORDER BY unique_cases DESC
            """
        ).fetchall()
        return [dict(r) for r in rows]

    @app.get("/api/v1/policy/rules", response_model=list[PolicyRuleOut])
    def list_policy_rules(actor: ActorContext = Depends(get_actor)):
        if actor.role == Role.CUSTOMER:
            raise HTTPException(status_code=403, detail="Customers cannot access internal policy rules.")
        rows = app.state.db.execute("SELECT * FROM policy_rules ORDER BY rule_id").fetchall()
        return [PolicyRuleOut(**dict(r)) for r in rows]

    @app.get("/api/v1/audit", response_model=list[AuditEventOut])
    def list_audit_events(
        limit: int = Query(default=50, ge=1, le=500),
        actor: ActorContext = Depends(get_actor),
    ):
        if actor.role not in {Role.AGENT, Role.OPS_MANAGER, Role.QA_REVIEWER, Role.ADMIN}:
            raise HTTPException(status_code=403, detail="Forbidden.")
        rows = app.state.db.execute(
            "SELECT * FROM audit_events ORDER BY event_id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [AuditEventOut(**dict(r)) for r in rows]

    from .v3_routes import register_v3_routes
    register_v3_routes(app, get_actor)

    return app


app = create_app()
