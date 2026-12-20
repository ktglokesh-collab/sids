export type Role = "customer" | "agent" | "ops_manager" | "qa_reviewer";

export interface RoleSession {
  role: Role;
  actorId: string;
  customerId?: string;
  geminiKey?: string;
}

export interface CustomerAccount {
  customer_id: string;
  display_name: string;
  city: string;
  area: string | null;
  default_route_id: string | null;
  preferred_language: string;
  order_count: number;
  case_count: number;
}

export interface Customer360 {
  customer: CustomerAccount & { phone_masked: string; email: string };
  orders: Array<{
    order_id: string;
    scheduled_delivery_date: string;
    order_status: string;
    sales_channel: string;
    product_id: string;
    quantity_ordered: number;
    unit_price_inr?: number;
    batch_id: string;
    delivery_status: string;
    route_id: string;
    rider_id: string;
    pod_timestamp_ist?: string;
  }>;
  prior_cases: Array<{
    case_id: string;
    status: string;
    channel: string;
    created_at_ist: string;
    latest_text: string;
    category: string | null;
    language_code: string | null;
    recommendation: string | null;
  }>;
  wallet_credits?: Array<{
    remedy_id: string;
    case_id: string;
    order_id: string;
    remedy_type: string;
    amount_inr: number;
    status: string;
    policy_clause: string;
    reason: string;
    created_at_utc: string;
  }>;
  simulated_wallet_balance_inr?: number;
}

export interface CaseSummary {
  case_id: string;
  customer_id: string | null;
  status: string;
  channel: string;
  city: string | null;
  interaction_count: number;
  latest_ticket_id: string;
  latest_complaint_text: string;
  created_at_ist: string;
  updated_at_ist: string;
}

export interface CaseDetail {
  case: CaseSummary;
  interactions: Array<{
    ticket_id: string;
    case_id: string;
    contact_sequence: number;
    is_repeat_contact: boolean;
    channel: string;
    city: string | null;
    complaint_text: string;
    created_at_ist: string;
    has_attachment: boolean;
    attachment_id: string | null;
  }>;
  customer_safe_status: {
    case_id: string;
    status: string;
    message: string;
    communications?: Array<{
      comm_id: number;
      direction: string;
      message_text: string;
      send_status: string;
      created_at: string;
    }>;
    updated_at_ist: string;
  };
  internal_notes: Array<{
    understanding?: Record<string, unknown> | null;
    recommendation?: Record<string, unknown> | null;
    decisions?: Array<Record<string, unknown>>;
    pattern?: Record<string, unknown> | null;
  }> | null;
  context_snapshot: Record<string, unknown> | null;
}

export interface ChatSessionSummary {
  session_id: string;
  customer_id: string;
  title: string;
  active_case_id: string | null;
  status: string;
  message_count: number;
  last_message_preview: string | null;
  created_at_utc: string;
  updated_at_utc: string;
}

export interface ChatSessionMessage {
  message_id: number;
  session_id: string;
  sender: "customer" | "assistant" | "system";
  message_text: string;
  case_id: string | null;
  attachment_id: string | null;
  attachment_url?: string | null;
  meta: Record<string, unknown>;
  created_at_utc: string;
}

export interface AgentRunStep {
  step: string;
  title?: string;
  status: string;
  latency_ms: number;
  tools: string[];
  summary: string;
  plain_summary?: string;
}

export interface StaffInterpretation {
  headline: string;
  personal_history_note: string;
  area_pattern_note: string;
  order_delivery_note: string;
  recommended_next_step: string;
  routed_label: string;
  severity_tone: "rose" | "amber" | "emerald" | "sky" | "neutral";
  customer_same_category_count: number;
  customer_total_complaints: number;
  area_peer_count: number;
  batch_related_cases: number;
}

export interface AgentRunTrace {
  run_id: string;
  case_id: string;
  ticket_id: string | null;
  autonomy_tier: string;
  final_disposition: string;
  total_latency_ms: number;
  steps: AgentRunStep[];
  interpretation?: StaffInterpretation | null;
  created_at_utc: string;
}

export interface ThinkingStep {
  step_id: string;
  label: string;
  status: "running" | "done";
  detail: string;
  tools: string[];
  latency_ms: number;
}

export interface SimulatedRemedy {
  executed: boolean;
  simulated: boolean;
  remedy_id: string;
  remedy_type: string;
  amount_inr: number;
  currency: string;
  status: string;
  policy_clause: string;
  reason: string;
}

export interface PolicyKbArticle {
  kb_id: string;
  title: string;
  categories: string[];
  summary: string;
  max_auto_credit_inr?: number;
}

export interface AutonomyStats {
  total_cases: number;
  ai_autonomous_resolved: number;
  ai_autonomous_escalated: number;
  ai_handled_total: number;
  human_oversight_pending: number;
  human_decided_or_overridden: number;
  autonomy_rate_pct: number;
  simulated_credits_count: number;
  simulated_credits_inr: number;
  auto_capas_opened: number;
  maturity_level: string;
}

export interface AutopilotSweepResult {
  scanned: number;
  autonomously_resolved: number;
  autonomously_escalated: number;
  flagged_for_human_oversight: number;
  simulated_credits_issued: number;
  simulated_credits_total_inr: number;
  auto_capas_created: number;
  duration_ms: number;
  stats: AutonomyStats;
}

export interface AgentTraceResponse {
  case_id: string;
  interpretation?: StaffInterpretation | null;
  runs: AgentRunTrace[];
  source_snapshots: Array<{
    entity_type: string;
    entity_id: string;
    source_system: string;
    source_label: string;
    freshness_status: string;
    snapshot_hash: string;
    retrieved_at_utc: string;
  }>;
  simulated_remedies?: Array<Record<string, unknown>>;
}

export interface RuntimeMetricsResponse {
  runtime: {
    started_at_utc: string;
    requests_total: number;
    errors_4xx: number;
    errors_5xx: number;
    avg_latency_ms: number;
    p95_latency_ms: number;
  };
  storage: {
    cases: number;
    interactions: number;
    sessions: number;
    agent_runs: number;
    qa_conclusions: number;
    simulated_remedies?: number;
  };
}

async function req<T>(path: string, session: RoleSession, init?: RequestInit): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    "X-Role": session.role,
    "X-Actor-Id": session.actorId,
  };
  if (session.role === "customer" && session.customerId) {
    headers["X-Customer-Id"] = session.customerId;
  }
  if (session.geminiKey) {
    headers["X-Gemini-Key"] = session.geminiKey;
  }
  const res = await fetch(path, { ...init, headers: { ...headers, ...(init?.headers || {}) } });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || `HTTP ${res.status}`);
  }
  return res.json();
}

export const api = {
  listCustomers: (session: RoleSession) =>
    req<CustomerAccount[]>("/api/v1/customers?limit=40", session),
  createCustomer: (
    session: RoleSession,
    payload: {
      display_name: string;
      city: string;
      area: string;
      preferred_language: string;
      product_id: string;
      quantity: number;
      delivery_status?: string;
    }
  ) =>
    req<Record<string, unknown>>("/api/v1/customers", session, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getCustomer360: (session: RoleSession, customerId: string) =>
    req<Customer360>(`/api/v1/customers/${encodeURIComponent(customerId)}/360`, session),
  customerChat: (
    session: RoleSession,
    payload: {
      customer_id: string;
      message: string;
      session_id?: string;
      order_id?: string;
      has_attachment?: boolean;
      image_base64?: string;
    }
  ) =>
    req<Record<string, unknown>>("/api/v1/customer/chat", session, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listSessions: (session: RoleSession, customerId: string) =>
    req<ChatSessionSummary[]>(`/api/v1/sessions?customer_id=${encodeURIComponent(customerId)}`, session),
  createSession: (session: RoleSession, customerId: string, title = "Care Conversation") =>
    req<ChatSessionSummary>(
      `/api/v1/sessions?customer_id=${encodeURIComponent(customerId)}&title=${encodeURIComponent(title)}`,
      session,
      { method: "POST" }
    ),
  getSession: (session: RoleSession, sessionId: string) =>
    req<{ session: ChatSessionSummary; messages: ChatSessionMessage[] }>(
      `/api/v1/sessions/${encodeURIComponent(sessionId)}`,
      session
    ),
  getAgentTrace: (session: RoleSession, caseId: string) =>
    req<AgentTraceResponse>(`/api/v1/cases/${encodeURIComponent(caseId)}/agent-trace`, session),
  listCases: (session: RoleSession, limit = 100) =>
    req<CaseSummary[]>(`/api/v1/cases?limit=${limit}`, session),
  getCase: (session: RoleSession, caseId: string) =>
    req<CaseDetail>(`/api/v1/cases/${encodeURIComponent(caseId)}`, session),
  recommendCase: (session: RoleSession, caseId: string) =>
    req<Record<string, unknown>>(`/api/v1/cases/${encodeURIComponent(caseId)}/recommend`, session, {
      method: "POST",
    }),
  decideCase: (
    session: RoleSession,
    caseId: string,
    payload: { action: string; rationale?: string; edited_reply_text?: string }
  ) =>
    req<Record<string, unknown>>(`/api/v1/cases/${encodeURIComponent(caseId)}/decide`, session, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listEscalations: (session: RoleSession) =>
    req<Array<Record<string, unknown>>>("/api/v1/ops/escalations", session),
  listSignals: (session: RoleSession) =>
    req<Array<Record<string, unknown>>>("/api/v1/ops/signals", session),
  listAreaPatterns: (session: RoleSession) =>
    req<Array<Record<string, unknown>>>("/api/v1/ops/area-patterns", session),
  listCapa: (session: RoleSession) =>
    req<Array<Record<string, unknown>>>("/api/v1/ops/capa", session),
  openCapa: (
    session: RoleSession,
    payload: {
      entity_type: string;
      entity_id: string;
      containment_action: string;
      corrective_action: string;
    }
  ) =>
    req<Record<string, unknown>>("/api/v1/ops/capa", session, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateCapa: (
    session: RoleSession,
    capaId: number,
    payload: { status: string; effectiveness_notes?: string }
  ) =>
    req<Record<string, unknown>>(`/api/v1/ops/capa/${capaId}`, session, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getQueue: (
    session: RoleSession,
    params: {
      search?: string;
      status?: string;
      urgency?: string;
      language?: string;
      category?: string;
      qa_only?: boolean;
      sort?: string;
      limit?: number;
    }
  ) => {
    const qs = new URLSearchParams();
    if (params.search) qs.set("search", params.search);
    if (params.status) qs.set("status", params.status);
    if (params.urgency) qs.set("urgency", params.urgency);
    if (params.language) qs.set("language", params.language);
    if (params.category) qs.set("category", params.category);
    if (params.qa_only) qs.set("qa_only", "true");
    if (params.sort) qs.set("sort", params.sort);
    if (params.limit) qs.set("limit", String(params.limit));
    return req<{
      items: Array<Record<string, unknown>>;
      total_filtered: number;
      counts: Record<string, number>;
    }>(`/api/v1/queue?${qs.toString()}`, session);
  },
  getCaseEvidence: (session: RoleSession, caseId: string) =>
    req<{
      case_id: string;
      case_version: number;
      evidence_classes: {
        "1_customer_claims": Array<Record<string, unknown>>;
        "2_visual_observations": Array<Record<string, unknown>>;
        "3_source_system_facts": Array<Record<string, unknown>>;
        "4_human_qa_conclusions": Array<Record<string, unknown>>;
      };
      policy_checks: Array<Record<string, unknown>>;
      demo_disclosure: string;
    }>(`/api/v1/cases/${encodeURIComponent(caseId)}/evidence`, session),
  decideCaseV3: (
    session: RoleSession,
    caseId: string,
    payload: {
      action: string;
      expected_case_version?: number;
      rationale?: string;
      edited_reply_text?: string;
      send_reply?: boolean;
    },
    idempotencyKey?: string
  ) =>
    req<Record<string, unknown>>(`/api/v1/cases/${encodeURIComponent(caseId)}/decision-v3`, session, {
      method: "POST",
      headers: idempotencyKey ? { "Idempotency-Key": idempotencyKey } : undefined,
      body: JSON.stringify(payload),
    }),
  requestHandoff: (session: RoleSession, caseId: string, reason: string) =>
    req<Record<string, unknown>>(`/api/v1/cases/${encodeURIComponent(caseId)}/handoff`, session, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),
  recordQaConclusion: (
    session: RoleSession,
    caseId: string,
    payload: { finding_status: string; checklist: Record<string, boolean>; conclusion_notes: string }
  ) =>
    req<Record<string, unknown>>(`/api/v1/cases/${encodeURIComponent(caseId)}/qa-conclusion`, session, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listIncidentsV3: (
    session: RoleSession,
    params?: { entity_type?: string; severity?: string; status?: string }
  ) => {
    const qs = new URLSearchParams();
    if (params?.entity_type) qs.set("entity_type", params.entity_type);
    if (params?.severity) qs.set("severity", params.severity);
    if (params?.status) qs.set("status", params.status);
    return req<Array<Record<string, unknown>>>(`/api/v1/incidents?${qs.toString()}`, session);
  },
  assignIncident: (session: RoleSession, incidentId: string, ownerId: string, ownerRole = "ops_manager") =>
    req<Record<string, unknown>>(`/api/v1/incidents/${encodeURIComponent(incidentId)}/assign`, session, {
      method: "POST",
      body: JSON.stringify({ owner_id: ownerId, owner_role: ownerRole }),
    }),
  addIncidentNote: (session: RoleSession, incidentId: string, hypothesis: string | undefined, evidenceNotes: string) =>
    req<Record<string, unknown>>(`/api/v1/incidents/${encodeURIComponent(incidentId)}/investigation`, session, {
      method: "POST",
      body: JSON.stringify({ hypothesis, evidence_notes: evidenceNotes }),
    }),
  recordIncidentDisposition: (session: RoleSession, incidentId: string, disposition: string, evidenceNotes: string) =>
    req<Record<string, unknown>>(`/api/v1/incidents/${encodeURIComponent(incidentId)}/disposition`, session, {
      method: "POST",
      body: JSON.stringify({ disposition, evidence_notes: evidenceNotes }),
    }),
  getOpsMetrics: (session: RoleSession) =>
    req<{
      window: string;
      kpis: Record<string, { value: number; denominator: number; definition: string }>;
      trends: Array<{ day: string; exposure: number; unique_cases: number; rate_per_1000: number }>;
      note: string;
    }>("/api/v1/ops/metrics", session),
  customerChatStream: async (
    session: RoleSession,
    payload: {
      customer_id: string;
      message: string;
      session_id?: string;
      order_id?: string;
      has_attachment?: boolean;
      image_base64?: string;
      pace_ms?: number;
    },
    onStep: (step: ThinkingStep) => void
  ): Promise<Record<string, unknown>> => {
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      "X-Role": session.role,
      "X-Actor-Id": session.actorId,
    };
    if (session.role === "customer" && session.customerId) {
      headers["X-Customer-Id"] = session.customerId;
    }
    if (session.geminiKey) {
      headers["X-Gemini-Key"] = session.geminiKey;
    }
    const res = await fetch("/api/v1/customer/chat/stream", {
      method: "POST",
      headers,
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: res.statusText }));
      throw new Error(err.detail || `HTTP ${res.status}`);
    }
    if (!res.body) {
      throw new Error("Streaming response unavailable.");
    }
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let finalPayload: Record<string, unknown> | null = null;

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() ?? "";
      for (const line of lines) {
        const trimmed = line.trim();
        if (!trimmed) continue;
        const parsed = JSON.parse(trimmed) as { type: string; payload?: Record<string, unknown> } & ThinkingStep;
        if (parsed.type === "step") {
          onStep(parsed);
        } else if (parsed.type === "result" && parsed.payload) {
          finalPayload = parsed.payload;
        }
      }
    }
    if (buffer.trim()) {
      const parsed = JSON.parse(buffer.trim()) as { type: string; payload?: Record<string, unknown> } & ThinkingStep;
      if (parsed.type === "step") onStep(parsed);
      if (parsed.type === "result" && parsed.payload) finalPayload = parsed.payload;
    }
    if (!finalPayload) {
      throw new Error("Chat stream closed without returning a final payload.");
    }
    return finalPayload;
  },
  listPolicyVersions: (session: RoleSession) =>
    req<Array<Record<string, unknown>>>("/api/v1/policy/versions", session),
  getPolicyKb: (session: RoleSession) =>
    req<{ kb_articles: PolicyKbArticle[]; demo_only: boolean }>("/api/v1/policy/kb", session),
  getRuntimeMetrics: (session: RoleSession) =>
    req<RuntimeMetricsResponse>("/api/v1/metrics/runtime", session),
  getBenchmarkRuns: (session: RoleSession) =>
    req<Record<string, unknown>>("/api/v1/benchmark/runs", session),
  getAutonomyStats: (session: RoleSession) =>
    req<AutonomyStats>("/api/v1/agent/autonomy-stats", session),
  runAutopilotSweep: (session: RoleSession, maxCases = 500) =>
    req<AutopilotSweepResult>(`/api/v1/agent/autopilot/sweep?max_cases=${maxCases}`, session, {
      method: "POST",
    }),
  overrideCase: (session: RoleSession, caseId: string, rationale: string, expectedCaseVersion?: number) =>
    req<{ case_id: string; new_status: string; version: number }>(
      `/api/v1/cases/${encodeURIComponent(caseId)}/override`,
      session,
      {
        method: "POST",
        body: JSON.stringify({ rationale, expected_case_version: expectedCaseVersion }),
      }
    ),
  listAudit: (session: RoleSession, limit = 40) =>
    req<Array<Record<string, unknown>>>(`/api/v1/audit?limit=${limit}`, session),
};
