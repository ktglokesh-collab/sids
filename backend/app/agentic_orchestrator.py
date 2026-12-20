"""5-Stage Autonomous Case Agent Orchestrator for ResolveIQ.

Executes end-to-end complaint intake, session threading, PII-minimized
understanding, typed connector port lookups, immutable source-context snapshot
persistence, operational pattern/exposure correlation, Sid's Farm policy KB
checks, eligible simulated wallet credit execution, and Gemini / grounded
concierge response generation — supporting both synchronous and live-streamed
thinking-step modes.
"""

import json
import sqlite3
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Generator, Optional

from .adapters.synthetic_demo import SyntheticDemoAdapter
from .ai_gateway import analyze_complaint, generate_concierge_response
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
from .pattern_engine import (
    analyze_patterns,
    build_staff_interpretation,
    humanize_delivery_status,
    humanize_product_name,
)
from .policy_engine import evaluate_policy
from .policy_kb import select_relevant_kb_clauses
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


def _compute_order_amount_inr(conn: sqlite3.Connection, order_id: Optional[str]) -> float:
    if not order_id:
        return 0.0
    row = conn.execute(
        """
        SELECT COALESCE(SUM(quantity_ordered * COALESCE(unit_price_inr, 72.0)), 0.0) AS total_inr
        FROM order_items
        WHERE order_id = ?
        """,
        (order_id,),
    ).fetchone()
    return round(float(row["total_inr"]), 2) if row else 0.0


def _maybe_issue_simulated_wallet_credit(
    conn: sqlite3.Connection,
    *,
    case_id: str,
    customer_id: str,
    context: Any,
    understanding: Any,
    policy: Any,
    pattern: Any,
    order_amount_inr: float,
    has_attachment: bool,
    now_iso: str,
) -> Optional[dict[str, Any]]:
    """Simulate an instant Sid's Farm Demo Wallet credit ONLY on clean, verified low-risk claims."""
    if policy.outcome == "QA_REVIEW_REQUIRED" or understanding.food_safety_cue or understanding.natural_variation_cue:
        return None
    if context.match_status != "VERIFIED" or context.channel_ownership != "DIRECT_SIDS_FARM":
        return None
    if understanding.category not in {"MISSED_DELIVERY", "SHORT_DELIVERY", "PACKAGING_DAMAGE", "WRONG_PRODUCT"}:
        return None
    if pattern.customer_total_complaints != 0 or pattern.customer_same_category_count != 0 or pattern.pattern_verdict != "NORMAL":
        return None
    if pattern.escalation_target in {"OPS_MANAGER", "QA_REVIEWER"}:
        return None
    if order_amount_inr <= 0.0 or order_amount_inr > 250.0:
        return None
    if conn.execute("SELECT 1 FROM simulated_remedies WHERE order_id = ?", (context.order_id,)).fetchone():
        return None

    delivery_verified_missing = (
        understanding.category in {"MISSED_DELIVERY", "SHORT_DELIVERY"}
        and (context.delivery_status in {"NOT_DELIVERED", "PARTIAL_DELIVERY"})
    )
    photo_verified_damage = (
        understanding.category in {"PACKAGING_DAMAGE", "WRONG_PRODUCT"}
        and has_attachment
    )
    if not (delivery_verified_missing or photo_verified_damage):
        return None

    remedy_id = f"WLT-SIM-{uuid.uuid4().hex[:8].upper()}"
    reason = (
        f"Verified {context.delivery_status} on {context.order_id}"
        if delivery_verified_missing
        else f"Photo-verified {understanding.category.lower()} on clean account ({context.order_id})"
    )
    conn.execute(
        """
        INSERT INTO simulated_remedies (
            remedy_id, case_id, customer_id, order_id, remedy_type,
            amount_inr, status, policy_clause, reason, created_at_utc
        ) VALUES (?, ?, ?, ?, 'SIMULATED_WALLET_CREDIT', ?, 'SIMULATED_CREDITED', 'POL-WALLET-01', ?, ?)
        """,
        (remedy_id, case_id, customer_id, context.order_id, order_amount_inr, reason, now_iso),
    )
    return {
        "executed": True,
        "simulated": True,
        "remedy_id": remedy_id,
        "remedy_type": "SIMULATED_WALLET_CREDIT",
        "amount_inr": order_amount_inr,
        "currency": "INR",
        "status": "SIMULATED_CREDITED",
        "policy_clause": "POL-WALLET-01",
        "reason": reason,
    }


def _step_event(
    step_id: str,
    label: str,
    status: str,
    detail: str,
    tools: list[str],
    latency_ms: float = 0.0,
) -> dict[str, Any]:
    return {
        "type": "step",
        "step_id": step_id,
        "label": label,
        "status": status,  # running | done
        "detail": detail,
        "tools": tools,
        "latency_ms": round(latency_ms, 1),
    }


def iter_autonomous_intake_pipeline(
    conn: sqlite3.Connection,
    customer_id: str,
    message: str,
    order_id: Optional[str] = None,
    has_attachment: bool = False,
    image_base64: Optional[str] = None,
    session_id: Optional[str] = None,
    gemini_key: Optional[str] = None,
    pace_ms: int = 0,
) -> Generator[dict[str, Any], None, None]:
    """Execute the full autonomous workflow, yielding live thinking events then final payload."""
    t_start = time.perf_counter()
    cust = conn.execute("SELECT * FROM customers WHERE customer_id = ?", (customer_id,)).fetchone()
    if not cust:
        raise LookupError(f"Customer {customer_id} not found.")

    steps_trace: list[dict[str, Any]] = []
    thinking_log: list[dict[str, Any]] = []

    def _emit(ev: dict[str, Any]) -> dict[str, Any]:
        if ev["status"] == "done":
            thinking_log.append({k: v for k, v in ev.items() if k != "type"})
        return ev

    # ------------------------------------------------------------------
    # STAGE 1: SESSION THREADING, OLDER TICKETS & INTAKE
    # ------------------------------------------------------------------
    yield _emit(_step_event(
        "session_history",
        "Looking up your past requests",
        "running",
        "Checking your account details and earlier conversations...",
        ["customers_360", "ensure_session"],
    ))
    if pace_ms > 0:
        time.sleep(pace_ms / 1000.0)

    t1 = time.perf_counter()
    session = ensure_session(conn, customer_id, session_id=session_id, title=message[:48])
    sid = session["session_id"]
    existing_case_id = session.get("active_case_id")

    prior_case_rows = conn.execute(
        """
        SELECT c.case_id, c.status, COALESCE(u.category, 'OTHER') AS category,
               (SELECT complaint_text FROM interactions i WHERE i.case_id = c.case_id ORDER BY contact_sequence DESC LIMIT 1) AS snippet
        FROM cases c
        LEFT JOIN understanding_outputs u ON u.case_id = c.case_id
        WHERE c.customer_id = ?
          AND (? IS NULL OR c.case_id != ?)
        ORDER BY c.updated_at_ist DESC
        """,
        (customer_id, existing_case_id, existing_case_id),
    ).fetchall()
    prior_total_preview = len(prior_case_rows)
    prior_snippets = [
        f"{r['case_id']} ({r['category']}, {r['status']}): {(r['snippet'] or '')[:60]}"
        for r in prior_case_rows[:3]
    ]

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
    lat1 = (time.perf_counter() - t1) * 1000
    steps_trace.append({
        "step": "1_INTAKE_AND_SESSION",
        "title": "Pulled customer ticket history",
        "status": "COMPLETED",
        "latency_ms": round(lat1, 1),
        "tools": ["ingest_interaction", "ensure_session"] + (["process_and_store_image"] if stored_attachment else []),
        "summary": f"Session {sid} -> Case {cid} (contact #{contact_seq}, repeat={is_repeat}, prior_cases={prior_total_preview})",
        "plain_summary": f"Checked {cust['display_name']}'s history: found {prior_total_preview} past ticket(s) (Contact #{contact_seq} on this case).",
    })
    yield _emit(_step_event(
        "session_history",
        "Looking up your past requests",
        "done",
        "Reviewed your account and recent support conversations",
        ["customers_360", "ensure_session"],
        lat1,
    ))

    # ------------------------------------------------------------------
    # STAGE 2: PII-MINIMIZED MULTILINGUAL UNDERSTANDING
    # ------------------------------------------------------------------
    yield _emit(_step_event(
        "understanding",
        "Understanding your concern",
        "running",
        "Reading your message so we check the right details...",
        ["ai_gateway"],
    ))
    if pace_ms > 0:
        time.sleep(pace_ms / 1000.0)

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
    lat2 = (time.perf_counter() - t2) * 1000
    cat_readable = understanding.category.replace("_", " ").lower()
    steps_trace.append({
        "step": "2_MULTILINGUAL_UNDERSTANDING",
        "title": "Read and classified customer wording",
        "status": "COMPLETED",
        "latency_ms": round(lat2, 1),
        "tools": [f"ai_gateway:{understanding.model_provider}"],
        "summary": f"lang={understanding.language_code}, cat={understanding.category}, urgency={understanding.urgency}, safety_cue={understanding.food_safety_cue}",
        "plain_summary": f"Identified {cat_readable} ({understanding.language_code}) · Priority: {'Urgent Safety' if understanding.food_safety_cue else understanding.urgency_tier}.",
    })
    yield _emit(_step_event(
        "understanding",
        "Understanding your concern",
        "done",
        f"Got it — checking details around your {cat_readable} concern",
        [f"ai_gateway:{understanding.model_provider}"],
        lat2,
    ))

    # ------------------------------------------------------------------
    # STAGE 3: TYPED PORT LOOKUPS & CURRENT ORDER DATA
    # ------------------------------------------------------------------
    yield _emit(_step_event(
        "current_order",
        "Checking your current order & delivery",
        "running",
        "Looking up today's order items, batch details, and morning delivery update...",
        ["OrderLookupPort", "DeliveryLookupPort", "BatchTraceabilityPort"],
    ))
    if pace_ms > 0:
        time.sleep(pace_ms / 1000.0)

    t3 = time.perf_counter()
    context = resolve_context(conn, ticket_id=tid, extracted_order_ref=understanding.extracted_order_ref)
    save_context_snapshot(conn, context)
    adapter = SyntheticDemoAdapter(conn)
    snapshot_refs = _persist_source_snapshots(conn, cid, adapter, context)
    order_amount_inr = _compute_order_amount_inr(conn, context.order_id)
    readable_product = humanize_product_name(context.product_id, context.product_name)
    readable_delivery = humanize_delivery_status(context.delivery_status)
    order_summary = {
        "order_id": context.order_id,
        "scheduled_delivery_date": context.order_date,
        "product_id": context.product_id,
        "product_name": context.product_name,
        "readable_product": readable_product,
        "quantity": context.quantity_ordered,
        "amount_inr": order_amount_inr,
        "delivery_status": context.delivery_status,
        "readable_delivery_status": readable_delivery,
        "pod_timestamp_ist": context.pod_timestamp_ist,
        "batch_id": context.batch_id,
        "batch_qa_status": context.batch_qa_status,
        "route_id": context.route_id,
        "channel_ownership": context.channel_ownership,
    }
    lat3 = (time.perf_counter() - t3) * 1000
    steps_trace.append({
        "step": "3_CONTEXT_PORT_LOOKUPS",
        "title": "Checked current order, batch, and rider drop",
        "status": "COMPLETED",
        "latency_ms": round(lat3, 1),
        "tools": ["CustomerLookupPort", "OrderLookupPort", "DispatchLookupPort", "BatchTraceabilityPort", "DeliveryLookupPort"],
        "summary": f"match={context.match_status} ({context.match_method}), order={context.order_id}, delivery={context.delivery_status}, snapshots={len(snapshot_refs)}",
        "plain_summary": (
            f"Verified Order {context.order_id} ({readable_product} × {context.quantity_ordered or 1}, ₹{order_amount_inr:.0f}) — morning status: {readable_delivery}."
            if context.order_id
            else "Could not verify an exact order record from this message yet."
        ),
    })
    yield _emit(_step_event(
        "current_order",
        "Checking your current order & delivery",
        "done",
        (
            f"Checked {readable_product} ({context.order_id}) · Morning status: {readable_delivery}"
            if context.order_id
            else "Checked your recent order records"
        ),
        ["OrderLookupPort", "DeliveryLookupPort", "BatchTraceabilityPort"],
        lat3,
    ))

    # ------------------------------------------------------------------
    # STAGE 4: POLICY CHECKS & OPERATIONAL PATTERN RADAR
    # ------------------------------------------------------------------
    yield _emit(_step_event(
        "policy_check",
        "Reviewing Sid's Farm care rules",
        "running",
        "Seeing the quickest and fairest way we can make this right for you...",
        ["evaluate_policy", "analyze_patterns", "PolicySourcePort"],
    ))
    if pace_ms > 0:
        time.sleep(pace_ms / 1000.0)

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
    policy = evaluate_policy(
        conn,
        understanding=understanding,
        context=context,
        has_attachment=has_attachment or bool(img_bytes),
    )
    has_missing_photo = "photo_evidence" in (policy.missing_information or [])
    kb_clauses = select_relevant_kb_clauses(
        understanding.category,
        pattern_verdict=pattern.pattern_verdict,
        has_missing_photo=has_missing_photo,
    )
    lat4 = (time.perf_counter() - t4) * 1000
    steps_trace.append({
        "step": "4_PATTERN_AND_EXPOSURE_RADAR",
        "title": "Compared customer history & area neighbors",
        "status": "COMPLETED",
        "latency_ms": round(lat4, 1),
        "tools": ["analyze_patterns", "select_relevant_kb_clauses"],
        "summary": f"verdict={pattern.pattern_verdict}, peers={pattern.area_other_customer_same_category_count}, kb={[k['kb_id'] for k in kb_clauses]}",
        "plain_summary": (
            f"Found {pattern.customer_same_category_count} prior similar ticket(s) for this customer and "
            f"{pattern.area_other_customer_same_category_count} other customer(s) in {pattern.area} with the same issue."
        ),
    })
    yield _emit(_step_event(
        "policy_check",
        "Reviewing Sid's Farm care rules",
        "done",
        "Checked Sid's Farm delivery & freshness care guidelines",
        ["evaluate_policy", "analyze_patterns", "PolicySourcePort"],
        lat4,
    ))

    # ------------------------------------------------------------------
    # STAGE 5: SIMULATED REMEDY / ESCALATION & HELPFUL LLM RESPONSE
    # ------------------------------------------------------------------
    yield _emit(_step_event(
        "remedy_and_llm",
        "Preparing your reply",
        "running",
        "Putting together your update and resolution now...",
        ["simulated_wallet_credit" if not understanding.food_safety_cue else "qa_escalation", "generate_concierge_response"],
    ))
    if pace_ms > 0:
        time.sleep(pace_ms / 1000.0)

    t5 = time.perf_counter()
    simulated_remedy = _maybe_issue_simulated_wallet_credit(
        conn,
        case_id=cid,
        customer_id=customer_id,
        context=context,
        understanding=understanding,
        policy=policy,
        pattern=pattern,
        order_amount_inr=order_amount_inr,
        has_attachment=has_attachment or bool(img_bytes),
        now_iso=now_iso,
    )

    if simulated_remedy:
        policy.outcome = "SIMULATED_REFUND_APPROVED"
        policy.recommendation = "SIMULATED_WALLET_CREDIT"
        policy.permitted_remedy = "SIMULATED_WALLET_CREDIT"
        policy.human_review_required = False
        final_status = "RESOLVED"
        autonomy_tier = "L3_SAFE_AUTONOMOUS"
    elif pattern.autonomous_resolution:
        final_status = "RESOLVED"
        autonomy_tier = "L3_SAFE_AUTONOMOUS"
    elif pattern.escalation_target in {"OPS_MANAGER", "QA_REVIEWER"} or understanding.food_safety_cue:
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

    bot_reply, reply_provider = generate_concierge_response(
        case_id=cid,
        complaint_text=message,
        understanding=understanding,
        order_summary=order_summary,
        prior_total=pattern.customer_total_complaints,
        same_cat_prior=pattern.customer_same_category_count,
        prior_snippets=prior_snippets,
        peer_count=pattern.area_other_customer_same_category_count,
        area=pattern.area,
        pattern_verdict=pattern.pattern_verdict,
        escalation_target=pattern.escalation_target,
        policy_id=policy.policy_id,
        policy_clause=policy.source_clause,
        kb_clauses=kb_clauses,
        simulated_remedy=simulated_remedy,
        has_missing_photo=has_missing_photo,
        natural_variation_cue=understanding.natural_variation_cue,
        recommended_bot_reply=pattern.recommended_bot_reply,
        api_key_override=gemini_key,
    )

    bundle = build_recommendation(cid, understanding, context, policy)
    bundle.draft_reply = bot_reply
    save_recommendation(conn, bundle)

    conn.execute(
        "UPDATE cases SET status = ?, updated_at_ist = ? WHERE case_id = ?",
        (final_status, now_iso, cid),
    )

    send_status = (
        "SIMULATED_WALLET_CREDIT_ISSUED"
        if simulated_remedy
        else ("AUTONOMOUS_BOT_RESOLVED" if pattern.autonomous_resolution else "BOT_ESCALATION_NOTICE")
    )
    conn.execute(
        """INSERT INTO customer_communications
        (case_id, direction, message_text, language_code, send_status, approved_by_role, approved_by_id, created_at)
        VALUES (?, 'OUTBOUND', ?, ?, ?, 'ai_concierge', ?, ?)""",
        (cid, bot_reply, understanding.language_code, send_status, reply_provider, now_iso),
    )

    staff_interpretation = build_staff_interpretation(
        pattern=pattern,
        category=understanding.category,
        delivery_status=context.delivery_status,
        product_label=readable_product,
        order_id=context.order_id,
        batch_id=context.batch_id,
        has_food_safety=understanding.food_safety_cue,
        has_missing_photo=has_missing_photo,
        simulated_remedy=simulated_remedy,
    )

    lat5 = (time.perf_counter() - t5) * 1000
    steps_trace.append({
        "step": "5_POLICY_AND_AUTONOMY_ROUTING",
        "title": "Decided routing & drafted response",
        "status": "COMPLETED",
        "latency_ms": round(lat5, 1),
        "tools": [
            "evaluate_policy",
            "build_recommendation",
            f"concierge:{reply_provider}",
            "SIMULATED_WALLET_CREDIT" if simulated_remedy else "RefundOrReplacementPort:DISABLED",
        ],
        "summary": (
            f"tier={autonomy_tier}, simulated_credit=INR {simulated_remedy['amount_inr']} ({simulated_remedy['remedy_id']})"
            if simulated_remedy
            else f"tier={autonomy_tier}, policy_outcome={policy.outcome}, status={final_status}"
        ),
        "plain_summary": staff_interpretation["headline"],
    })

    remedy_step_detail = (
        f"Credited ₹{simulated_remedy['amount_inr']:.0f} to your Sid's Farm wallet"
        if simulated_remedy
        else (
            "Shared with our Quality team for immediate review"
            if (understanding.food_safety_cue or pattern.escalation_target == "QA_REVIEWER")
            else (
                "Sent to our delivery operations team to sort out"
                if pattern.escalation_target == "OPS_MANAGER"
                else "Ready for you below"
            )
        )
    )
    yield _emit(_step_event(
        "remedy_and_llm",
        "Preparing your reply",
        "done",
        remedy_step_detail,
        ["evaluate_policy", reply_provider],
        lat5,
    ))

    total_ms = int((time.perf_counter() - t_start) * 1000)
    run_id = f"RUN-{uuid.uuid4().hex[:10].upper()}"
    conn.execute(
        """
        INSERT INTO agent_runs (
            run_id, case_id, ticket_id, autonomy_tier, final_disposition,
            total_latency_ms, steps_json, interpretation_json, created_at_utc
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            run_id,
            cid,
            tid,
            autonomy_tier,
            final_status,
            total_ms,
            json.dumps(steps_trace, ensure_ascii=False),
            json.dumps(staff_interpretation, ensure_ascii=False),
            now_iso,
        ),
    )

    reply_meta = {
        "case_id": cid,
        "ticket_id": tid,
        "status": final_status,
        "run_id": run_id,
        "autonomy_tier": autonomy_tier,
        "reply_provider": reply_provider,
        "simulated_remedy": simulated_remedy,
        "thinking_steps": thinking_log,
        "understanding": {"food_safety_cue": understanding.food_safety_cue},
    }
    conn.execute(
        """
        INSERT INTO chat_messages (session_id, sender, message_text, case_id, attachment_id, meta_json, created_at_utc)
        VALUES (?, 'assistant', ?, ?, NULL, ?, ?)
        """,
        (sid, bot_reply, cid, json.dumps(reply_meta, ensure_ascii=False), _now_utc()),
    )
    new_title = (
        session["title"]
        if session["message_count"] > 0
        else f"{understanding.category.replace('_', ' ').title()} · {order_ref or cid}"
    )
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
        actor_id=reply_provider,
        details={
            "run_id": run_id,
            "session_id": sid,
            "autonomy_tier": autonomy_tier,
            "pattern_verdict": pattern.pattern_verdict,
            "autonomous_resolution": pattern.autonomous_resolution or bool(simulated_remedy),
            "escalation_target": pattern.escalation_target,
            "area": pattern.area,
            "simulated_remedy": simulated_remedy,
        },
    )
    conn.commit()
    log_event(
        "agent_run_completed",
        run_id=run_id,
        session_id=sid,
        case_id=cid,
        autonomy_tier=autonomy_tier,
        reply_provider=reply_provider,
        simulated_credit=simulated_remedy["amount_inr"] if simulated_remedy else 0.0,
        final_status=final_status,
        total_ms=total_ms,
    )

    yield {
        "type": "result",
        "payload": {
            "session_id": sid,
            "case_id": cid,
            "ticket_id": tid,
            "status": final_status,
            "bot_reply": bot_reply,
            "reply_provider": reply_provider,
            "simulated_remedy": simulated_remedy,
            "thinking_steps": thinking_log,
            "kb_clauses": kb_clauses,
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
        },
    }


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
    """Run the 5-stage autonomous intake pipeline synchronously and return the final result."""
    final_payload: Optional[dict[str, Any]] = None
    for event in iter_autonomous_intake_pipeline(
        conn=conn,
        customer_id=customer_id,
        message=message,
        order_id=order_id,
        has_attachment=has_attachment,
        image_base64=image_base64,
        session_id=session_id,
        gemini_key=gemini_key,
        pace_ms=0,
    ):
        if event.get("type") == "result":
            final_payload = event["payload"]
    if final_payload is None:
        raise RuntimeError("Pipeline terminated without producing a final payload.")
    return final_payload
