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
    batch_id: string;
    delivery_status: string;
    route_id: string;
    rider_id: string;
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
      order_id?: string;
      has_attachment?: boolean;
      image_base64?: string;
    }
  ) =>
    req<Record<string, unknown>>("/api/v1/customer/chat", session, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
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
  listPolicyVersions: (session: RoleSession) =>
    req<Array<Record<string, unknown>>>("/api/v1/policy/versions", session),
  listAudit: (session: RoleSession, limit = 40) =>
    req<Array<Record<string, unknown>>>(`/api/v1/audit?limit=${limit}`, session),
};
