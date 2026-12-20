"""5-Stage Autonomous Case Agent Orchestrator for ResolveIQ.

Executes end-to-end complaint intake, session threading, PII-minimized
understanding, typed connector port lookups, immutable source-context snapshot
persistence, operational pattern/exposure correlation, and deterministic
policy routing with complete step-level execution traces.
"""

import json
import sqlite3
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from .adapters.synthetic_demo import SyntheticDemoAdapter
from .ai_gateway import analyze_complaint
from .attachments import decode_base64_image, process_and_store_image
from .context_resolver import resolve_context
from .db import (
    ingest_interaction,
    record_audit_event,
    save_context_snapshot,
    save_recommendation,
    save_understanding,
)
from .models import ClassifierPayload, InteractionIngestRequest
from .observability import log_event
from .pattern_engine import analyze_patterns
from .policy_engine import evaluate_policy
from .recommendation_service import build_recommendation


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _persist_source_snapshots(
    conn: sqlite3.Connection,
    case_id: str,
    adapter: SyntheticDemoAdapter,
    context: Any,
) -> list[str]:
    """Persist immutable SHA-256 source-system snapshots for every linked entity."""
    recorded: list[str] = []
    lookups = []
    if context.customer_id:
        lookups.append(("customer", adapter.get_customer(context.customer_id)))
    if context.order_id:
        lookups.append(("order", adapter.get_order(context.order_id)))
        lookups.append(("dispatch", adapter.get_dispatch_for_order(context.order_id)))
        lookups.append(("delivery", adapter.get_delivery_for_order(context.order_id)))
    if context.batch_id:
        lookups.append(("batch", adapter.get_batch(context.batch_id)))
    if context.route_id:
        lookups.append(("route", adapter.get_route(context.route_id)))
    if context.rider_id:
        lookups.append(("rider", adapter.get_rider(context.rider_id)))

    for etype, env in lookups:
        conn.execute(
            """
            INSERT INTO source_context_snapshots (
                case_id, entity_type, entity_id, source_system, source_record_id,
                match_method, match_confidence, freshness_status, source_label,
                snapshot_hash, payload_json, retrieved_at_utc
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                case_id,
                etype,
                env.source_record_id,
                env.source_system,
                env.source_record_id,
                context.match_method,
                float(context.match_confidence),
                "LIVE_CACHE" if env.source_label != "MISSING" else "MISSING",
                env.source_label,
                env.snapshot_hash,
                json.dumps(env.data or {}, default=str),
                env.retrieved_at_utc,
            ),
        )
        recorded.append(f"{etype}:{env.source_record_id}({env.source_label})")
    return recorded


def ensure_session(
    conn: sqlite3.Connection,
    customer_id: str,
    session_id: Optional[str] = None,
    title: Optional[str] = None,
) -> dict:
    """Fetch an existing chat session or create a new persisted session."""
    now = _now_utc()
    if session_id:
        row = conn.execute(
            "SELECT * FROM chat_sessions WHERE session_id = ? AND customer_id = ?",
            (session_id, customer_id),
        ).fetchone()
        if row:
            return dict(row)

    new_sid = session_id or f"SESS-{uuid.uuid4().hex[:10].upper()}"
    conn.execute(
        """
        INSERT INTO chat_sessions (
            session_id, customer_id, title, active_case_id, status,
            message_count, last_message_preview, created_at_utc, updated_at_utc
        ) VALUES (?, ?, ?, NULL, 'ACTIVE', 0, '', ?, ?)
        """,
        (new_sid, customer_id, title or "New Care Conversation", now, now),
    )
    conn.commit()
    return dict(conn.execute("SELECT * FROM chat_sessions WHERE session_id = ?", (new_sid,)).fetchone())


def run_autonomous_intake_pipeline(
    conn: sqlite3.Connection,
    customer_id: str,
    message: str,
    order_id: Optional[str] = None,
    has_attachment: bool = False,
    image_base64: Optional[str] = None,
    session_id: Optional[str] = None,
    gemini_key: Optional[str] = None,
) -> dict[str, Any]:
    """Execute the 5-stage autonomous agent workflow with session persistence & tracing."""
    t_start = time.perf_counter()
    cust = conn.execute("SELECT * FROM customers WHERE customer_id = ?", (customer_id,)).fetchone()
    if not cust:
        raise LookupError(f"Customer {customer_id} not found.")

    steps_trace: list[dict[str, Any]] = []

    # ------------------------------------------------------------------
    # STAGE 1: SESSION THREADING, ATTACHMENT VALIDATION & INTAKE
    # ------------------------------------------------------------------
    t1 = time.perf_counter()
    session = ensure_session(conn, customer_id, session_id=session_id, title=message[:48])
    sid = session["session_id"]
    existing_case_id = session.get("active_case_id")

    order_ref = order_id
    if not order_ref:
        latest_ord = conn.execute(
            "SELECT order_id FROM orders WHERE customer_id = ? ORDER BY scheduled_delivery_date DESC LIMIT 1",
            (customer_id,),
        ).fetchone()
        if latest_ord:
            order_ref = latest_ord["order_id"]

    ts_ms = int(datetime.now(timezone.utc).timestamp() * 1000) % 10000000
    rand_tag = uuid.uuid4().hex[:4].upper()
    tid = f"TKT-CHAT-{ts_ms}-{rand_tag}"
    cid = existing_case_id or f"CASE-CHAT-{ts_ms}"
    now_iso = _now_utc()

    contact_seq = 1
    is_repeat = False
    parent_tid = None
    if existing_case_id:
        prev = conn.execute(
            "SELECT ticket_id, contact_sequence FROM interactions WHERE case_id = ? ORDER BY contact_sequence DESC LIMIT 1",
            (existing_case_id,),
        ).fetchone()
        if prev:
            contact_seq = int(prev["contact_sequence"]) + 1
            is_repeat = True
            parent_tid = prev["ticket_id"]

    ingest_interaction(
        conn,
        InteractionIngestRequest(
            ticket_id=tid,
            case_id=cid,
            parent_ticket_id=parent_tid,
            contact_sequence=contact_seq,
            is_repeat_contact=is_repeat,
            customer_provided_order_ref=order_ref,
            channel="sid_app",
            city=cust["city"],
            complaint_text=message,
            created_at_ist=now_iso,
            has_attachment=has_attachment or bool(image_base64),
            customer_id=customer_id,
        ),
        actor_role="customer",
        actor_id=customer_id,
    )

    img_bytes = None
    stored_attachment = None
    if image_base64:
        img_bytes = decode_base64_image(image_base64)
        stored_attachment = process_and_store_image(
            conn, img_bytes, original_filename="customer_upload.png", case_id=cid, ticket_id=tid
        )

    conn.execute(
        """
        INSERT INTO chat_messages (session_id, sender, message_text, case_id, attachment_id, meta_json, created_at_utc)
        VALUES (?, 'customer', ?, ?, ?, ?, ?)
        """,
        (
            sid,
            message,
            cid,
            stored_attachment["attachment_id"] if stored_attachment else None,
            json.dumps({"ticket_id": tid, "signed_token": stored_attachment["signed_token"]} if stored_attachment else {"ticket_id": tid}),
            now_iso,
        ),
    )
    steps_trace.append({
        "step": "1_INTAKE_AND_SESSION",
        "status": "COMPLETED",
        "latency_ms": round((time.perf_counter() - t1) * 1000, 1),
        "tools": ["ingest_interaction", "ensure_session"] + (["process_and_store_image"] if stored_attachment else []),
        "summary": f"Session {sid} -> Case {cid} (contact #{contact_seq}, repeat={is_repeat})",
    })

    # ------------------------------------------------------------------
    # STAGE 2: PII-MINIMIZED MULTILINGUAL UNDERSTANDING
    # ------------------------------------------------------------------
    t2 = time.perf_counter()
    understanding = analyze_complaint(
        ClassifierPayload(
            ticket_id=tid,
            complaint_text=message,
            has_attachment=has_attachment or bool(img_bytes),
        ),
        image_bytes=img_bytes,
        api_key_override=gemini_key,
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
    steps_trace.append({
        "step": "2_MULTILINGUAL_UNDERSTANDING",
        "status": "COMPLETED",
        "latency_ms": round((time.perf_counter() - t2) * 1000, 1),
        "tools": [f"ai_gateway:{understanding.model_provider}"],
        "summary": f"lang={understanding.language_code}, cat={understanding.category}, urgency={understanding.urgency}, safety_cue={understanding.food_safety_cue}",
    })

    # ------------------------------------------------------------------
    # STAGE 3: TYPED PORT LOOKUPS & IMMUTABLE SOURCE SNAPSHOTS
    # ------------------------------------------------------------------
    t3 = time.perf_counter()
    context = resolve_context(conn, ticket_id=tid, extracted_order_ref=understanding.extracted_order_ref)
    save_context_snapshot(conn, context)
    adapter = SyntheticDemoAdapter(conn)
    snapshot_refs = _persist_source_snapshots(conn, cid, adapter, context)
    steps_trace.append({
        "step": "3_CONTEXT_PORT_LOOKUPS",
        "status": "COMPLETED",
        "latency_ms": round((time.perf_counter() - t3) * 1000, 1),
        "tools": ["CustomerLookupPort", "OrderLookupPort", "DispatchLookupPort", "BatchTraceabilityPort", "DeliveryLookupPort"],
        "summary": f"match={context.match_status} ({context.match_method}), snapshots={len(snapshot_refs)}",
    })

    # ------------------------------------------------------------------
    # STAGE 4: OPERATIONAL PATTERN & EXPOSURE CORRELATION
    # ------------------------------------------------------------------
    t4 = time.perf_counter()
    pattern = analyze_patterns(
        conn,
        customer_id=customer_id,
        category=understanding.category,
        order_id=context.order_id,
        batch_id=context.batch_id,
        route_id=context.route_id or cust["default_route_id"],
        exclude_case_id=cid,
    )
    steps_trace.append({
        "step": "4_PATTERN_AND_EXPOSURE_RADAR",
        "status": "COMPLETED",
        "latency_ms": round((time.perf_counter() - t4) * 1000, 1),
        "tools": ["analyze_patterns"],
        "summary": f"verdict={pattern.pattern_verdict}, autonomous={pattern.autonomous_resolution}, target={pattern.escalation_target}",
    })

    # ------------------------------------------------------------------
    # STAGE 5: DETERMINISTIC POLICY & AUTONOMY ROUTING
    # ------------------------------------------------------------------
    t5 = time.perf_counter()
    policy = evaluate_policy(
        conn,
        understanding=understanding,
        context=context,
        has_attachment=has_attachment or bool(img_bytes),
    )
    bundle = build_recommendation(cid, understanding, context, policy)
    save_recommendation(conn, bundle)

    if pattern.autonomous_resolution and pattern.recommended_bot_reply:
        bot_reply = pattern.recommended_bot_reply
        final_status = "RESOLVED"
        autonomy_tier = "L3_SAFE_AUTONOMOUS"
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
    else:
        if pattern.escalation_target in {"OPS_MANAGER", "QA_REVIEWER"} or understanding.food_safety_cue:
            final_status = "ESCALATED"
            autonomy_tier = "L1_URGENT_ESCALATE" if understanding.food_safety_cue else "L2_SPECIALIST_ESCALATE"
            q_type = "QA_INVESTIGATION" if (pattern.escalation_target == "QA_REVIEWER" or understanding.food_safety_cue) else "OPS_DELIVERY_EXCEPTION"
            o_role = "qa_reviewer" if (pattern.escalation_target == "QA_REVIEWER" or understanding.food_safety_cue) else "ops_manager"
            conn.execute(
                """INSERT INTO investigations
                (case_id, queue_type, owner_role, status, notes, batch_id, route_id, created_at, updated_at)
                VALUES (?, ?, ?, 'OPEN', ?, ?, ?, ?, ?)""",
                (cid, q_type, o_role, pattern.explanation, context.batch_id, context.route_id or cust["default_route_id"], now_iso, now_iso),
            )
        else:
            final_status = "PENDING_APPROVAL"
            autonomy_tier = "L2_GUIDED_AGENT_DRAFT"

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

    steps_trace.append({
        "step": "5_POLICY_AND_AUTONOMY_ROUTING",
        "status": "COMPLETED",
        "latency_ms": round((time.perf_counter() - t5) * 1000, 1),
        "tools": ["evaluate_policy", "build_recommendation", "RefundOrReplacementPort:DISABLED"],
        "summary": f"tier={autonomy_tier}, policy_outcome={policy.outcome}, status={final_status}",
    })

    total_ms = int((time.perf_counter() - t_start) * 1000)
    run_id = f"RUN-{uuid.uuid4().hex[:10].upper()}"
    conn.execute(
        """
        INSERT INTO agent_runs (
            run_id, case_id, ticket_id, autonomy_tier, final_disposition,
            total_latency_ms, steps_json, created_at_utc
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (run_id, cid, tid, autonomy_tier, final_status, total_ms, json.dumps(steps_trace), now_iso),
    )

    # Persist assistant message & update session metadata
    reply_meta = {
        "case_id": cid,
        "ticket_id": tid,
        "status": final_status,
        "run_id": run_id,
        "autonomy_tier": autonomy_tier,
        "understanding": understanding.model_dump(),
        "pattern": pattern.model_dump(),
    }
    conn.execute(
        """
        INSERT INTO chat_messages (session_id, sender, message_text, case_id, attachment_id, meta_json, created_at_utc)
        VALUES (?, 'assistant', ?, ?, NULL, ?, ?)
        """,
        (sid, bot_reply, cid, json.dumps(reply_meta), _now_utc()),
    )
    new_title = session["title"] if session["message_count"] > 0 else f"{understanding.category.replace('_', ' ').title()} · {order_ref or cid}"
    conn.execute(
        """
        UPDATE chat_sessions
        SET active_case_id = ?, title = ?, status = ?, message_count = message_count + 2,
            last_message_preview = ?, updated_at_utc = ?
        WHERE session_id = ?
        """,
        (cid, new_title[:64], final_status, message[:90], _now_utc(), sid),
    )

    record_audit_event(
        conn,
        entity_type="case",
        entity_id=cid,
        action="AI_CONCIERGE_TRIAGED",
        actor_role="ai_concierge",
        actor_id=understanding.model_provider,
        details={
            "run_id": run_id,
            "session_id": sid,
            "autonomy_tier": autonomy_tier,
            "pattern_verdict": pattern.pattern_verdict,
            "autonomous_resolution": pattern.autonomous_resolution,
            "escalation_target": pattern.escalation_target,
            "area": pattern.area,
        },
    )
    conn.commit()
    log_event(
        "agent_run_completed",
        run_id=run_id,
        session_id=sid,
        case_id=cid,
        autonomy_tier=autonomy_tier,
        final_status=final_status,
        total_ms=total_ms,
    )

    return {
        "session_id": sid,
        "case_id": cid,
        "ticket_id": tid,
        "status": final_status,
        "bot_reply": bot_reply,
        "attachment": stored_attachment,
        "agent_run": {
            "run_id": run_id,
            "autonomy_tier": autonomy_tier,
            "total_latency_ms": total_ms,
            "steps": steps_trace,
        },
        "understanding": understanding.model_dump(),
        "context": context.model_dump(),
        "pattern": pattern.model_dump(),
        "policy": policy.model_dump(),
    }
