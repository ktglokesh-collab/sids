import { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Bot,
  Camera,
  Check,
  Cpu,
  Database,
  Edit3,
  MessageSquareText,
  RefreshCw,
  RotateCcw,
  Search,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  XCircle,
} from "lucide-react";
import { AgentTraceResponse, AutonomyStats, CaseDetail, Customer360 } from "../api";
import { Badge } from "./ui";

export function AgentConsole({
  queueItems,
  queueCounts,
  filters,
  setFilters,
  selectedCaseId,
  onSelectCase,
  caseDetail,
  evidenceData,
  agentCust360,
  agentTrace,
  autonomyStats,
  draftReply,
  setDraftReply,
  rationale,
  setRationale,
  onRecommend,
  onDecideV3,
  onRunAutopilot,
  onOverrideCase,
  busy,
}: {
  queueItems: Array<Record<string, unknown>>;
  queueCounts: Record<string, number>;
  filters: {
    search: string;
    status: string;
    urgency: string;
    language: string;
    qa_only: boolean;
    sort: string;
  };
  setFilters: (f: typeof filters) => void;
  selectedCaseId: string | null;
  onSelectCase: (id: string) => void;
  caseDetail: CaseDetail | null;
  evidenceData: {
    case_version: number;
    evidence_classes: {
      "1_customer_claims": Array<Record<string, unknown>>;
      "2_visual_observations": Array<Record<string, unknown>>;
      "3_source_system_facts": Array<Record<string, unknown>>;
      "4_human_qa_conclusions": Array<Record<string, unknown>>;
    };
    policy_checks: Array<Record<string, unknown>>;
    demo_disclosure: string;
  } | null;
  agentCust360: Customer360 | null;
  agentTrace: AgentTraceResponse | null;
  autonomyStats: AutonomyStats | null;
  draftReply: string;
  setDraftReply: (v: string) => void;
  rationale: string;
  setRationale: (v: string) => void;
  onRecommend: () => void;
  onDecideV3: (action: string) => void;
  onRunAutopilot: () => Promise<void>;
  onOverrideCase: () => Promise<void>;
  busy: boolean;
}) {
  const [showFilters, setShowFilters] = useState(false);

  // Keyboard shortcuts: Alt+J (next case), Alt+K (prev case), Alt+R (re-evaluate)
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (!e.altKey || queueItems.length === 0) return;
      const key = e.key.toLowerCase();
      if (key === "j" || key === "k") {
        e.preventDefault();
        const idx = queueItems.findIndex((c) => String(c.case_id) === selectedCaseId);
        const nextIdx =
          key === "j"
            ? Math.min(queueItems.length - 1, Math.max(0, idx + 1))
            : Math.max(0, idx - 1);
        const targetId = String(queueItems[nextIdx]?.case_id || "");
        if (targetId) onSelectCase(targetId);
      } else if (key === "r" && selectedCaseId) {
        e.preventDefault();
        onRecommend();
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [queueItems, selectedCaseId, onSelectCase, onRecommend]);

  const understanding = caseDetail?.internal_notes?.[0]?.understanding as Record<string, unknown> | undefined;
  const recommendation = caseDetail?.internal_notes?.[0]?.recommendation as Record<string, unknown> | undefined;
  const decisions = (caseDetail?.internal_notes?.[0]?.decisions as Array<Record<string, unknown>>) || [];

  const ev1 = evidenceData?.evidence_classes?.["1_customer_claims"] || [];
  const ev2 = evidenceData?.evidence_classes?.["2_visual_observations"] || [];
  const ev3 = evidenceData?.evidence_classes?.["3_source_system_facts"] || [];
  const ev4 = evidenceData?.evidence_classes?.["4_human_qa_conclusions"] || [];
  const checks = evidenceData?.policy_checks || [];

  return (
    <div className="flex min-h-0 flex-1 flex-col overflow-y-auto bg-[#FAF9F7] lg:grid lg:grid-cols-[350px_1fr_390px] lg:overflow-hidden">
      {/* LEFT ZONE: Work Queue + High-Autonomy Oversight Controls */}
      <aside className="flex shrink-0 flex-col border-b border-[#E5E2DC] bg-white lg:min-h-0 lg:border-b-0 lg:border-r">
        <div className="border-b border-[#EFECE6] p-4">
          <div className="flex items-center justify-between gap-2">
            <h2 className="font-sf-display text-lg font-bold uppercase text-[#070608]">Supervisor Queue</h2>
            <Badge tone={(autonomyStats?.autonomy_rate_pct || 0) >= 50 ? "emerald" : "amber"}>
              {autonomyStats?.autonomy_rate_pct ?? 0}% AI Handled
            </Badge>
          </div>

          {/* Autopilot Sweep Box */}
          <div className="mt-2.5 rounded-2xl bg-[#FAF9F7] p-3 ring-1 ring-[#EFECE6]">
            <div className="flex items-center justify-between text-[11px] font-semibold text-[#4A404B]">
              <span className="inline-flex items-center gap-1 font-bold text-[#070608]">
                <Bot className="h-3.5 w-3.5 text-[#0F3D24]" />
                {autonomyStats?.maturity_level || "L2 · Copilot"}
              </span>
              <span className="tabular-nums">
                {autonomyStats?.ai_handled_total ?? 0}/{autonomyStats?.total_cases ?? 0}
              </span>
            </div>
            <div className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-[#EFECE6]">
              <div
                className="h-full rounded-full bg-[#0F3D24] transition-all"
                style={{ width: `${Math.min(100, autonomyStats?.autonomy_rate_pct || 4)}%` }}
              />
            </div>
            <button
              type="button"
              disabled={busy}
              onClick={onRunAutopilot}
              className="mt-2.5 inline-flex h-9 w-full items-center justify-center gap-1.5 rounded-full bg-[#070608] px-3 text-xs font-semibold text-[#FBD880] transition hover:bg-[#1E1A1E] disabled:opacity-40"
            >
              <Sparkles className="h-3.5 w-3.5" />
              {busy ? "Running Autopilot..." : "Run AI Autopilot Sweep"}
            </button>
          </div>

          {/* Oversight Queue Quick Tabs */}
          <div className="mt-3 grid grid-cols-4 gap-1 rounded-xl bg-[#EFECE6] p-1 text-[11px] font-semibold">
            {(
              [
                ["ACTIVE", `Active (${queueCounts.open_or_pending ?? 0})`],
                ["EXCEPTIONS", `Review (${queueCounts.exceptions_pending ?? 0})`],
                ["AI_RESOLVED", `AI Done (${queueCounts.ai_resolved ?? 0})`],
                ["ALL", "All"],
              ] as const
            ).map(([st, lbl]) => (
              <button
                key={st}
                type="button"
                onClick={() => setFilters({ ...filters, status: st })}
                className={`truncate rounded-lg px-1.5 py-1.5 transition ${
                  filters.status === st
                    ? "bg-white text-[#070608] shadow-xs"
                    : "text-[#4A404B] hover:text-[#070608]"
                }`}
              >
                {lbl}
              </button>
            ))}
          </div>

          <div className="mt-2.5 grid grid-cols-3 gap-2 text-center">
            <div className="rounded-2xl bg-[#F5EEE7] px-2 py-1.5">
              <div className="text-sm font-bold tabular-nums text-[#070608]">{queueCounts.exceptions_pending ?? queueCounts.open_or_pending ?? 0}</div>
              <div className="text-[11px] font-medium text-[#4A404B]">Human Queue</div>
            </div>
            <div className="rounded-2xl bg-[#FCE4DF] px-2 py-1.5">
              <div className="text-sm font-bold tabular-nums text-[#8E2416]">{queueCounts.qa_escalated ?? 0}</div>
              <div className="text-[11px] font-medium text-[#8E2416]">QA / Ops Esc</div>
            </div>
            <div className="rounded-2xl bg-[#D8EDE2] px-2 py-1.5">
              <div className="text-sm font-bold tabular-nums text-[#0F3D24]">{queueCounts.ai_resolved ?? 0}</div>
              <div className="text-[11px] font-medium text-[#0F3D24]">AI Resolved</div>
            </div>
          </div>

          <div className="relative mt-3">
            <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[#6A616B]" />
            <input
              value={filters.search}
              onChange={(e) => setFilters({ ...filters, search: e.target.value })}
              placeholder="Search case, order, customer..."
              aria-label="Search queue"
              className="h-10 w-full rounded-xl border border-[#D4CFC7] bg-[#FAF9F7] pl-9 pr-3 text-sm text-[#070608] focus:border-[#070608] focus:bg-white focus:outline-none"
            />
          </div>

          <div className="mt-2.5 flex items-center justify-between gap-2">
            <select
              aria-label="Sort queue"
              value={filters.sort}
              onChange={(e) => setFilters({ ...filters, sort: e.target.value })}
              className="h-9 rounded-xl border border-[#D4CFC7] bg-white px-2.5 text-xs font-semibold text-[#070608]"
            >
              <option value="urgency">Sort: Urgency</option>
              <option value="newest">Sort: Newest</option>
              <option value="oldest">Sort: Oldest</option>
              <option value="repeat">Sort: Repeat contact</option>
            </select>
            <button
              type="button"
              onClick={() => setShowFilters(!showFilters)}
              className="h-9 rounded-xl border border-[#D4CFC7] px-3 text-xs font-semibold text-[#070608] hover:bg-[#F5EEE7]"
            >
              {showFilters ? "Hide Filters" : "Filters"}
            </button>
          </div>

          {showFilters && (
            <div className="mt-2.5 grid grid-cols-2 gap-2 rounded-2xl bg-[#F5EEE7] p-3 text-xs">
              <select
                value={filters.status}
                onChange={(e) => setFilters({ ...filters, status: e.target.value })}
                className="h-9 rounded-lg border border-[#D4CFC7] bg-white px-2"
              >
                <option value="ACTIVE">Active Queue</option>
                <option value="EXCEPTIONS">Needs Human Oversight</option>
                <option value="AI_RESOLVED">AI Resolved (Audit)</option>
                <option value="ESCALATED">Escalated (QA / Ops)</option>
                <option value="PENDING_APPROVAL">Pending Approval</option>
                <option value="RESOLVED">All Resolved</option>
                <option value="ALL">All Cases</option>
              </select>
              <select
                value={filters.urgency}
                onChange={(e) => setFilters({ ...filters, urgency: e.target.value })}
                className="h-9 rounded-lg border border-[#D4CFC7] bg-white px-2"
              >
                <option value="ALL">All Urgencies</option>
                <option value="CRITICAL">CRITICAL (P0)</option>
                <option value="HIGH">HIGH (P1)</option>
                <option value="MEDIUM">MEDIUM (P2)</option>
                <option value="LOW">LOW (P3)</option>
              </select>
              <select
                value={filters.language}
                onChange={(e) => setFilters({ ...filters, language: e.target.value })}
                className="h-9 rounded-lg border border-[#D4CFC7] bg-white px-2"
              >
                <option value="ALL">All Languages</option>
                <option value="en">en</option>
                <option value="te">te</option>
                <option value="hi">hi</option>
                <option value="te-Latn">te-Latn</option>
                <option value="hi-Latn">hi-Latn</option>
              </select>
              <label className="flex items-center gap-2 px-1 font-semibold text-[#070608]">
                <input
                  type="checkbox"
                  checked={filters.qa_only}
                  onChange={(e) => setFilters({ ...filters, qa_only: e.target.checked })}
                />
                QA Only
              </label>
            </div>
          )}
        </div>

        <div className="max-h-[340px] flex-1 space-y-2 overflow-y-auto p-3 lg:max-h-none">
          {queueItems.map((c) => {
            const cid = String(c.case_id);
            const selected = cid === selectedCaseId;
            const urg = String(c.ai_urgency || "MEDIUM");
            return (
              <button
                key={cid}
                type="button"
                onClick={() => onSelectCase(cid)}
                className={`w-full rounded-2xl border p-3.5 text-left transition ${
                  selected
                    ? "border-[#070608] bg-[#FBD880]/25 shadow-xs"
                    : "border-[#EFECE6] bg-white hover:bg-[#FAF9F7]"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate font-mono text-xs font-bold text-[#070608]">{cid}</span>
                  <Badge tone={urg === "CRITICAL" ? "rose" : urg === "HIGH" ? "amber" : "neutral"}>
                    {String(c.status)}
                  </Badge>
                </div>
                <p className="mt-1.5 line-clamp-2 text-sm text-[#070608]">{String(c.latest_complaint_text || "")}</p>
                <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-[#6A616B]">
                  <span>{String(c.city || "—")}</span>
                  <span>· {String(c.language_code || "en")}</span>
                  {Number(c.interaction_count || 1) > 1 && (
                    <Badge tone="amber">Repeat ×{String(c.interaction_count)}</Badge>
                  )}
                  {Boolean(c.food_safety_cue) && <Badge tone="rose">Safety Cue</Badge>}
                </div>
              </button>
            );
          })}
          {queueItems.length === 0 && (
            <div className="p-8 text-center text-sm text-[#6A616B]">No cases match current filters.</div>
          )}
        </div>
      </aside>

      {/* CENTER ZONE: Case Header + 4 Distinct Evidence Classes */}
      <main className="space-y-5 p-4 md:p-6 lg:min-h-0 lg:overflow-y-auto">
        {!caseDetail ? (
          <div className="rounded-3xl bg-white p-12 text-center text-sm text-[#6A616B] shadow-xs">
            Select a case from the queue to inspect conversation and 4-class evidence.
          </div>
        ) : (
          <>
            {/* Case Header */}
            <div className="flex flex-wrap items-center justify-between gap-4 rounded-3xl bg-white p-5 shadow-[0_4px_20px_rgba(7,6,8,0.04)]">
              <div>
                <div className="flex flex-wrap items-center gap-2.5">
                  <h2 className="font-mono text-lg font-bold text-[#070608]">{caseDetail.case.case_id}</h2>
                  <Badge tone={caseDetail.case.status === "RESOLVED" ? "emerald" : caseDetail.case.status === "ESCALATED" ? "rose" : "amber"}>
                    {caseDetail.case.status}
                  </Badge>
                  <Badge tone="neutral">v{evidenceData?.case_version ?? 1}</Badge>
                </div>
                <div className="mt-1.5 text-sm text-[#4A404B]">
                  {agentCust360?.customer.display_name || caseDetail.case.customer_id || "Unlinked"} ·{" "}
                  {caseDetail.case.city || "—"} · Channel: <span className="font-semibold">{caseDetail.case.channel}</span>
                </div>
              </div>
              <button
                type="button"
                disabled={busy}
                onClick={onRecommend}
                className="inline-flex h-10 items-center gap-2 rounded-full border border-[#070608] bg-white px-4 text-sm font-semibold text-[#070608] hover:bg-[#070608] hover:text-white"
              >
                <RefreshCw className="h-4 w-4" /> Re-evaluate Case
              </button>
            </div>

            {/* Staff-Only Plain-English History & Pattern Interpretation */}
            {agentTrace?.interpretation && (() => {
              const interp = agentTrace.interpretation;
              return (
                <section className="rounded-3xl border-2 border-[#FBD880] bg-[#FFFDF7] p-5 shadow-[0_6px_24px_rgba(7,6,8,0.04)]">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="flex items-center gap-2 font-sf-display text-base font-bold uppercase text-[#070608]">
                      <AlertTriangle className="h-4 w-4 text-[#070608]" />
                      History &amp; Pattern Conclusion (Staff Only)
                    </h3>
                    <Badge tone={interp.severity_tone || "amber"}>
                      {interp.routed_label}
                    </Badge>
                  </div>
                  <p className="mt-2.5 text-[15px] font-bold leading-snug text-[#070608]">
                    {interp.headline}
                  </p>
                  <div className="mt-3.5 grid grid-cols-1 gap-3 md:grid-cols-3">
                    <div className="rounded-2xl bg-white p-3.5 ring-1 ring-[#EFECE6]">
                      <div className="text-[11px] font-bold uppercase tracking-wider text-[#6A616B]">
                        Customer&apos;s Past History
                      </div>
                      <p className="mt-1 text-xs leading-relaxed text-[#070608]">
                        {interp.personal_history_note}
                      </p>
                    </div>
                    <div className="rounded-2xl bg-white p-3.5 ring-1 ring-[#EFECE6]">
                      <div className="text-[11px] font-bold uppercase tracking-wider text-[#6A616B]">
                        Neighborhood / Route Check
                      </div>
                      <p className="mt-1 text-xs leading-relaxed text-[#070608]">
                        {interp.area_pattern_note}
                      </p>
                    </div>
                    <div className="rounded-2xl bg-white p-3.5 ring-1 ring-[#EFECE6]">
                      <div className="text-[11px] font-bold uppercase tracking-wider text-[#6A616B]">
                        Order &amp; Morning Drop
                      </div>
                      <p className="mt-1 text-xs leading-relaxed text-[#070608]">
                        {interp.order_delivery_note}
                      </p>
                    </div>
                  </div>
                  <div className="mt-3 rounded-2xl bg-[#F5EEE7] px-3.5 py-2.5 text-xs text-[#070608]">
                    <span className="font-bold">Recommended Action: </span>
                    {interp.recommended_next_step}
                  </div>
                </section>
              );
            })()}

            {/* 1. Customer Claim (Warm Sand Surface #F5EEE7) */}
            <section className="rounded-3xl bg-[#F5EEE7] p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="flex items-center gap-2 font-sf-display text-base font-bold uppercase text-[#070608]">
                  <MessageSquareText className="h-4 w-4" />
                  1. Customer Claim (Unverified)
                </h3>
                <Badge tone="neutral">Original Preserved · {String(understanding?.language_code || "unknown")}</Badge>
              </div>
              <div className="mt-3.5 space-y-2.5">
                {(ev1.length > 0 ? ev1 : (caseDetail.interactions as unknown as Array<Record<string, unknown>>)).map((inter, idx) => (
                  <div key={idx} className="rounded-2xl bg-white p-4 text-sm shadow-xs">
                    <div className="flex items-center justify-between text-xs text-[#6A616B]">
                      <span className="font-mono font-semibold">{String(inter.ticket_id)} · Contact #{String(inter.contact_sequence)}</span>
                      <span>{String(inter.created_at_ist).slice(0, 19)}</span>
                    </div>
                    <p className="mt-2 text-base font-medium leading-relaxed text-[#070608]">
                      {String(inter.original_text || inter.complaint_text || "")}
                    </p>
                  </div>
                ))}
                {Boolean(understanding?.english_translation) && (
                  <div className="rounded-2xl bg-white/80 px-4 py-3 text-sm text-[#4A404B]">
                    <span className="font-bold text-[#070608]">Translation / Summary: </span>
                    {String(understanding?.english_translation)}
                  </div>
                )}
              </div>
            </section>

            {/* 2. Visual Observation */}
            <section className="rounded-3xl bg-white p-5 shadow-[0_4px_20px_rgba(7,6,8,0.03)]">
              <div className="flex items-center justify-between">
                <h3 className="flex items-center gap-2 font-sf-display text-base font-bold uppercase text-[#070608]">
                  <Camera className="h-4 w-4" />
                  2. Visual Observation (Not QA Certification)
                </h3>
                <Badge tone="neutral">{ev2.length} attachment(s)</Badge>
              </div>
              {ev2.length === 0 ? (
                <p className="mt-2.5 text-sm text-[#6A616B]">
                  {String(understanding?.image_observation || "No photo attachment uploaded for this case.")}
                </p>
              ) : (
                <div className="mt-3.5 grid grid-cols-1 gap-4 sm:grid-cols-2">
                  {ev2.map((att) => (
                    <div key={String(att.attachment_id)} className="rounded-2xl bg-[#FAF9F7] p-3 text-sm">
                      <img
                        src={`/api/v1/attachments/${encodeURIComponent(String(att.attachment_id))}?thumb=true&token=${encodeURIComponent(String(att.signed_token))}`}
                        alt="Case visual evidence"
                        className="h-32 w-full rounded-xl bg-white object-cover"
                      />
                      <div className="mt-2.5 flex items-center justify-between text-xs text-[#6A616B]">
                        <span className="font-mono font-semibold">{String(att.attachment_id)}</span>
                        <Badge tone="emerald">EXIF Stripped</Badge>
                      </div>
                      <ul className="mt-2 list-disc pl-4 text-xs text-[#4A404B]">
                        {((att.visual_observations as string[]) || []).map((o, i) => (
                          <li key={i}>{o}</li>
                        ))}
                      </ul>
                    </div>
                  ))}
                </div>
              )}
            </section>

            {/* 3. Source-System Facts (Sid's Farm Pastel Sky Blue #DFF7FF) */}
            <section className="rounded-3xl bg-[#DFF7FF] p-5">
              <div className="flex items-center justify-between">
                <h3 className="flex items-center gap-2 font-sf-display text-base font-bold uppercase text-[#070608]">
                  <Database className="h-4 w-4 text-[#0B4F6C]" />
                  3. Source-System Facts (Verified Identifiers)
                </h3>
                <Badge tone="sky">SYNTHETIC DEMO</Badge>
              </div>
              {ev3.length === 0 ? (
                <div className="mt-3 flex items-center gap-2.5 rounded-2xl bg-white/90 p-3.5 text-sm text-[#8E2416]">
                  <AlertTriangle className="h-5 w-5 shrink-0" />
                  <span>
                    {String(caseDetail.context_snapshot?.abstention_reason || "Missing or unverified order context — abstained from auto-linking.")}
                  </span>
                </div>
              ) : (
                <div className="mt-4 grid grid-cols-2 gap-4 rounded-2xl bg-white/90 p-4 sm:grid-cols-3">
                  {ev3.map((env, idx) => (
                    <div key={idx}>
                      <div className="text-xs font-bold uppercase tracking-wider text-[#6A616B]">
                        {String(env.entity)}
                        {env.source_label === "MISSING" && <span className="ml-1 text-amber-700">· MISSING</span>}
                      </div>
                      <div className="mt-1 font-mono text-sm font-bold text-[#070608]">
                        {String(env.source_record_id)}
                      </div>
                      <div className="text-xs text-[#6A616B]">{String(env.source_system)}</div>
                    </div>
                  ))}
                </div>
              )}
            </section>

            {/* 4. Human QA Conclusion (Sid's Farm Pastel Mint #D8EDE2) */}
            <section className="rounded-3xl bg-[#D8EDE2] p-5">
              <div className="flex items-center justify-between">
                <h3 className="flex items-center gap-2 font-sf-display text-base font-bold uppercase text-[#070608]">
                  <ShieldCheck className="h-4 w-4 text-[#0F3D24]" />
                  4. Human QA Conclusion
                </h3>
                <Badge tone={ev4.length > 0 ? "emerald" : "neutral"}>
                  {ev4.length > 0 ? "Human Recorded" : "Pending"}
                </Badge>
              </div>
              {ev4.length === 0 ? (
                <p className="mt-2.5 text-sm text-[#0F3D24]/80">
                  No human QA conclusion recorded yet. AI cannot author QA conclusions.
                </p>
              ) : (
                <div className="mt-3 space-y-2.5">
                  {ev4.map((q, i) => (
                    <div key={i} className="rounded-2xl bg-white p-4 text-sm">
                      <div className="flex items-center justify-between">
                        <span className="font-bold text-[#0F3D24]">{String(q.finding_status)}</span>
                        <span className="text-xs text-[#6A616B]">
                          {String(q.reviewer_id)} · {String(q.created_at_utc).slice(0, 16)}
                        </span>
                      </div>
                      <p className="mt-1.5 text-[#070608]">{String(q.conclusion_notes)}</p>
                    </div>
                  ))}
                </div>
              )}
            </section>

            {/* 5. Autonomous Agent Pipeline Execution Trace */}
            <section className="rounded-3xl border border-[#EFECE6] bg-white p-5 shadow-[0_4px_20px_rgba(7,6,8,0.03)]">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="flex items-center gap-2 font-sf-display text-base font-bold uppercase text-[#070608]">
                  <Cpu className="h-4 w-4 text-[#78AFBF]" />
                  Autonomous Agent Pipeline Trace
                </h3>
                {agentTrace?.runs?.[0] ? (
                  <div className="flex items-center gap-2">
                    <Badge
                      tone={
                        agentTrace.runs[0].autonomy_tier.includes("URGENT")
                          ? "rose"
                          : agentTrace.runs[0].autonomy_tier.includes("SPECIALIST")
                          ? "amber"
                          : agentTrace.runs[0].autonomy_tier.includes("AUTONOMOUS")
                          ? "emerald"
                          : "sky"
                      }
                    >
                      {agentTrace.runs[0].autonomy_tier}
                    </Badge>
                    <span className="font-mono text-xs font-semibold text-[#6A616B]">
                      {agentTrace.runs[0].total_latency_ms} ms
                    </span>
                  </div>
                ) : (
                  <Badge tone="neutral">Idle</Badge>
                )}
              </div>

              {!agentTrace?.runs?.length ? (
                <p className="mt-2.5 text-sm text-[#6A616B]">
                  No recorded autonomous intake run for this legacy case yet. Live customer chats record a full 5-stage tool trace here.
                </p>
              ) : (
                <div className="mt-3.5 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl bg-[#FAF9F7] px-3.5 py-2 text-xs text-[#4A404B]">
                    <span>
                      Run <span className="font-mono font-bold text-[#070608]">{agentTrace.runs[0].run_id}</span>
                    </span>
                    <span>
                      Disposition: <span className="font-semibold text-[#070608]">{agentTrace.runs[0].final_disposition}</span>
                    </span>
                  </div>
                  {agentTrace.simulated_remedies && agentTrace.simulated_remedies.length > 0 && (
                    <div className="rounded-2xl border border-[#0F3D24]/20 bg-[#D8EDE2]/75 px-3.5 py-2.5 text-xs text-[#0F3D24]">
                      <div className="font-bold">
                        Simulated Wallet Credit Issued: ₹{Number(agentTrace.simulated_remedies[0].amount_inr || 0).toFixed(0)}{" "}
                        ({String(agentTrace.simulated_remedies[0].remedy_id)})
                      </div>
                      <div className="mt-0.5 text-[11px] text-[#0F3D24]/85">
                        {String(agentTrace.simulated_remedies[0].policy_clause)} · {String(agentTrace.simulated_remedies[0].reason)}
                      </div>
                    </div>
                  )}
                  <div className="space-y-2">
                    {agentTrace.runs[0].steps.map((st, idx) => (
                      <div key={idx} className="rounded-2xl border border-[#EFECE6] bg-[#FAF9F7]/70 p-3 text-xs">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <Activity className="h-3.5 w-3.5 text-[#0F3D24]" />
                            <span className="font-bold text-[#070608]">{idx + 1}. {st.title || st.step}</span>
                          </div>
                          <div className="flex items-center gap-2">
                            <span className="font-mono text-[#6A616B]">{st.latency_ms} ms</span>
                            <Badge tone="emerald">{st.status}</Badge>
                          </div>
                        </div>
                        <p className="mt-1.5 text-[#4A404B]">{st.plain_summary || st.summary}</p>
                        {st.tools?.length > 0 && (
                          <div className="mt-1.5 flex flex-wrap gap-1.5">
                            {st.tools.map((t) => (
                              <span key={t} className="rounded-md bg-white px-2 py-0.5 font-mono text-[10px] font-semibold text-[#0B4F6C] ring-1 ring-[#E5E2DC]">
                                {t}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                  {agentTrace.source_snapshots?.length > 0 && (
                    <div className="border-t border-[#EFECE6] pt-2.5 text-[11px] text-[#6A616B]">
                      Snapshot provenance:{" "}
                      {agentTrace.source_snapshots.slice(0, 3).map((s) => `${s.entity_type}:${s.entity_id}#${s.snapshot_hash.slice(0, 8)}`).join(" · ")}
                    </div>
                  )}
                </div>
              )}
            </section>
          </>
        )}
      </main>

      {/* RIGHT ZONE: Decision & Deterministic Policy */}
      <aside className="flex flex-col border-t border-[#E5E2DC] bg-white p-5 lg:min-h-0 lg:overflow-y-auto lg:border-l lg:border-t-0">
        <div className="flex items-center justify-between">
          <h2 className="font-sf-display text-lg font-bold uppercase text-[#070608]">Decision &amp; Policy</h2>
          <Badge tone="amber">DEMO_POLICY_ONLY</Badge>
        </div>

        {!caseDetail ? (
          <p className="mt-4 text-sm text-[#6A616B]">Select a case to view policy checks and reply draft.</p>
        ) : (
          <div className="mt-4 space-y-4">
            <div className="rounded-2xl bg-[#FAF9F7] p-4">
              <div className="flex items-center justify-between">
                <span className="text-sm font-bold text-[#070608]">{String(understanding?.category || "UNCLASSIFIED")}</span>
                <Badge tone={understanding?.food_safety_cue ? "rose" : "neutral"}>
                  {String(understanding?.urgency || "P2")}
                </Badge>
              </div>
              <div className="mt-1.5 text-xs text-[#6A616B]">
                Provider: {String(understanding?.model_provider || "local")} · Confidence:{" "}
                <span className="font-semibold text-[#070608]">
                  {understanding?.confidence ? Number(understanding.confidence).toFixed(2) : "—"}
                </span>
              </div>
            </div>

            {recommendation && (
              <div className="rounded-2xl border border-[#EFECE6] p-4">
                <div className="text-xs font-bold uppercase tracking-wider text-[#6A616B]">
                  Deterministic Policy Result
                </div>
                <div className="mt-1.5 text-sm font-bold text-[#070608]">
                  {String(recommendation.recommendation)}
                </div>
                <div className="mt-1 text-xs text-[#4A404B]">
                  Rule {String(recommendation.policy_id)} ({String(recommendation.policy_version)}) · Approver:{" "}
                  <span className="font-semibold">{String(recommendation.required_approver)}</span>
                </div>
                {checks.length > 0 && (
                  <div className="mt-3 space-y-2 border-t border-[#EFECE6] pt-3">
                    {checks.map((ck, i) => (
                      <div key={i} className="flex items-center justify-between gap-2 text-xs">
                        <span className="text-[#4A404B]">{String(ck.condition)}</span>
                        <Badge tone={ck.result === "PASS" ? "emerald" : ck.result === "FAIL" ? "rose" : "amber"}>
                          {String(ck.result)}
                        </Badge>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            <div>
              <label className="text-sm font-bold text-[#070608]">
                Customer Reply Draft ({String(recommendation?.draft_language || "en")})
              </label>
              <textarea
                rows={4}
                value={draftReply}
                onChange={(e) => setDraftReply(e.target.value)}
                className="mt-1.5 w-full rounded-2xl border border-[#D4CFC7] bg-[#FAF9F7] p-3 text-sm leading-relaxed text-[#070608] focus:border-[#070608] focus:bg-white focus:outline-none"
              />
              <p className="mt-1.5 text-xs text-[#6A616B]">
                Demo mode records <span className="font-mono font-semibold">SIMULATED_SENT</span>. No live message or refund executed.
              </p>
            </div>

            <div>
              <label className="text-sm font-bold text-[#070608]">Agent Rationale (Audited)</label>
              <input
                value={rationale}
                onChange={(e) => setRationale(e.target.value)}
                placeholder="Optional audit note..."
                className="mt-1.5 h-10 w-full rounded-xl border border-[#D4CFC7] bg-[#FAF9F7] px-3.5 text-sm"
              />
            </div>

            {caseDetail.case.status === "RESOLVED" ? (
              <div className="space-y-2.5 rounded-2xl border border-[#0F3D24]/25 bg-[#D8EDE2]/60 p-4">
                <div className="flex items-center gap-2 text-xs font-bold text-[#0F3D24]">
                  <Bot className="h-4 w-4" /> Resolved Autonomously / Closed
                </div>
                <p className="text-xs text-[#0F3D24]/90">
                  Customer already received the finalized response. Supervisors can reopen this ticket below if human override is needed.
                </p>
                <button
                  type="button"
                  disabled={busy}
                  onClick={onOverrideCase}
                  className="inline-flex h-10 w-full items-center justify-center gap-1.5 rounded-full border border-[#070608] bg-white text-xs font-semibold text-[#070608] hover:bg-[#F5EEE7] disabled:opacity-40"
                >
                  <RotateCcw className="h-3.5 w-3.5" /> Supervisor Override / Reopen
                </button>
              </div>
            ) : (
              <div className="grid grid-cols-2 gap-2.5 pt-1">
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => onDecideV3("APPROVE")}
                  className="inline-flex h-11 items-center justify-center gap-1.5 rounded-full bg-[#070608] text-sm font-semibold text-[#FBD880] hover:bg-[#1E1A1E] disabled:opacity-40"
                >
                  <Check className="h-4 w-4" /> Approve
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => onDecideV3("MODIFY")}
                  className="inline-flex h-11 items-center justify-center gap-1.5 rounded-full border border-[#070608] bg-white text-sm font-semibold text-[#070608] hover:bg-[#F5EEE7] disabled:opacity-40"
                >
                  <Edit3 className="h-4 w-4" /> Edit &amp; Send
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => onDecideV3("ESCALATE_QA")}
                  className="inline-flex h-11 items-center justify-center gap-1.5 rounded-full bg-[#FCE4DF] text-sm font-semibold text-[#8E2416] hover:bg-[#f9d3cc] disabled:opacity-40"
                >
                  <ShieldAlert className="h-4 w-4" /> Escalate QA
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => onDecideV3("REJECT")}
                  className="inline-flex h-11 items-center justify-center gap-1.5 rounded-full border border-[#D4CFC7] bg-white text-sm font-semibold text-[#4A404B] hover:bg-[#FAF9F7] disabled:opacity-40"
                >
                  <XCircle className="h-4 w-4" /> Reject
                </button>
              </div>
            )}

            {decisions.length > 0 && (
              <div className="border-t border-[#EFECE6] pt-3">
                <div className="text-xs font-bold uppercase tracking-wider text-[#6A616B]">
                  Recent Audit Decisions
                </div>
                <div className="mt-2 space-y-1.5">
                  {decisions.slice(0, 3).map((d, i) => (
                    <div key={i} className="flex items-center justify-between rounded-xl bg-[#FAF9F7] px-3 py-2 text-xs">
                      <span className="font-semibold text-[#070608]">{String(d.action)}</span>
                      <span className="text-[#6A616B]">{String(d.actor_id)}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </aside>
    </div>
  );
}
