import { useState } from "react";
import { Bot, ClipboardList, Cpu, Download, Gauge, Info, Scale, ShieldCheck, Sparkles, UserPlus, Wrench } from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AutonomyStats, PolicyKbArticle, RuntimeMetricsResponse } from "../api";
import { Badge } from "./ui";

type OpsSubTab = "operations" | "qa_review" | "investigation" | "governance";

const KPI_TINTS = [
  "bg-[#DFF7FF]",
  "bg-[#FCE4DF]/75",
  "bg-[#FBD880]/35",
  "bg-[#D8EDE2]",
];

export function OpsCommand({
  opsRole,
  setOpsRole,
  metrics,
  incidents,
  qaCases,
  capas,
  policyVersions,
  policyKb,
  autonomyStats,
  onRunAutopilot,
  runtimeMetrics,
  benchmarkReport,
  onAssignIncident,
  onAddIncidentNote,
  onRecordDisposition,
  onRecordQaConclusion,
  onOpenCapa,
  onCloseCapa,
}: {
  opsRole: "ops_manager" | "qa_reviewer";
  setOpsRole: (r: "ops_manager" | "qa_reviewer") => void;
  metrics: {
    window: string;
    kpis: Record<string, { value: number; denominator: number; definition: string }>;
    trends: Array<{ day: string; exposure: number; unique_cases: number; rate_per_1000: number }>;
  } | null;
  incidents: Array<Record<string, unknown>>;
  qaCases: Array<Record<string, unknown>>;
  capas: Array<Record<string, unknown>>;
  policyVersions: Array<Record<string, unknown>>;
  policyKb: PolicyKbArticle[];
  autonomyStats: AutonomyStats | null;
  onRunAutopilot: () => Promise<void>;
  runtimeMetrics: RuntimeMetricsResponse | null;
  benchmarkReport: Record<string, unknown> | null;
  onAssignIncident: (incId: string, ownerId: string) => Promise<void>;
  onAddIncidentNote: (incId: string, hypothesis: string, note: string) => Promise<void>;
  onRecordDisposition: (incId: string, disposition: string, note: string) => Promise<void>;
  onRecordQaConclusion: (
    caseId: string,
    payload: { finding_status: string; checklist: Record<string, boolean>; conclusion_notes: string }
  ) => Promise<void>;
  onOpenCapa: (s: Record<string, unknown>) => Promise<void>;
  onCloseCapa: (capaId: number) => Promise<void>;
}) {
  async function downloadWithRole(url: string, filename: string) {
    const res = await fetch(url, {
      headers: {
        "X-Role": opsRole,
        "X-Actor-Id": opsRole === "qa_reviewer" ? "qa-lead-01" : "ops-mgr-01",
      },
    });
    if (!res.ok) return;
    const blob = await res.blob();
    const objUrl = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = objUrl;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(objUrl);
  }
  const [subTab, setSubTab] = useState<OpsSubTab>("operations");
  const [entityFilter, setEntityFilter] = useState<string>("ALL");
  const [selectedIncId, setSelectedIncId] = useState<string | null>(
    incidents[0] ? String(incidents[0].incident_id) : null
  );
  const [selectedQaCaseId, setSelectedQaCaseId] = useState<string | null>(
    qaCases[0] ? String(qaCases[0].case_id) : null
  );

  const [ownerInput, setOwnerInput] = useState("ops-lead-hyd");
  const [hypothesisInput, setHypothesisInput] = useState("");
  const [noteInput, setNoteInput] = useState("");
  const [dispositionChoice, setDispositionChoice] = useState("CONFIRMED_OPERATIONAL_ISSUE");
  const [dispositionNote, setDispositionNote] = useState("");

  const [qaFinding, setQaFinding] = useState("CONFIRMED_DEFECT");
  const [qaNotes, setQaNotes] = useState("");
  const [qaChecks, setQaChecks] = useState({
    visual_pack_inspected: true,
    batch_trace_checked: true,
    customer_claim_reviewed: true,
  });

  const filteredIncidents = incidents.filter(
    (inc) => entityFilter === "ALL" || inc.entity_type === entityFilter
  );
  const activeInc =
    incidents.find((i) => String(i.incident_id) === selectedIncId) || filteredIncidents[0] || null;
  const activeQaCase =
    qaCases.find((c) => String(c.case_id) === selectedQaCaseId) || qaCases[0] || null;

  const kpiEntries = metrics?.kpis
    ? Object.entries(metrics.kpis).filter(([k]) => k !== "unresolved_backlog")
    : [];

  return (
    <div className="min-h-0 flex-1 overflow-y-auto bg-[#FAF9F7] p-6 md:p-10">
      <div className="mx-auto max-w-7xl space-y-8">
        {/* Header & Sub-tabs */}
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="font-sf-display text-3xl font-bold uppercase tracking-wide text-[#070608]">
              Operations &amp; QA Control Tower
            </h1>
            <p className="mt-1 text-sm text-[#4A404B]">
              Exposure-normalized rates, 95% Wilson CIs, human QA review &amp; incident dispositions
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <div className="inline-flex rounded-full bg-[#EFECE6] p-1">
              {(
                [
                  ["operations", "Operations"],
                  ["qa_review", "QA Review"],
                  ["investigation", "Incident Investigation"],
                  ["governance", "Governance & Metrics"],
                ] as const
              ).map(([id, label]) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => setSubTab(id)}
                  className={`rounded-full px-4 py-2 text-sm font-semibold transition ${
                    subTab === id
                      ? "bg-white text-[#070608] shadow-sm ring-1 ring-[#070608]/15"
                      : "text-[#4A404B] hover:text-[#070608]"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
            <div className="inline-flex rounded-full border border-[#D4CFC7] bg-white p-1">
              <button
                type="button"
                onClick={() => setOpsRole("ops_manager")}
                className={`rounded-full px-3.5 py-1.5 text-xs font-semibold ${
                  opsRole === "ops_manager" ? "bg-[#070608] text-[#FBD880]" : "text-[#4A404B]"
                }`}
              >
                Ops Manager
              </button>
              <button
                type="button"
                onClick={() => setOpsRole("qa_reviewer")}
                className={`rounded-full px-3.5 py-1.5 text-xs font-semibold ${
                  opsRole === "qa_reviewer" ? "bg-[#070608] text-[#FBD880]" : "text-[#4A404B]"
                }`}
              >
                QA Reviewer
              </button>
            </div>
            <button
              type="button"
              onClick={() => downloadWithRole("/api/v1/ops/export/incidents.csv", "resolveiq_incidents.csv")}
              className="inline-flex items-center gap-1.5 rounded-full border border-[#D4CFC7] bg-white px-3.5 py-2 text-xs font-semibold text-[#070608] hover:border-[#070608]"
            >
              <Download className="h-3.5 w-3.5" /> CSV
            </button>
            <button
              type="button"
              onClick={() => downloadWithRole("/api/v1/ops/export/audit.json", "resolveiq_audit_export.json")}
              className="inline-flex items-center gap-1.5 rounded-full border border-[#D4CFC7] bg-white px-3.5 py-2 text-xs font-semibold text-[#070608] hover:border-[#070608]"
            >
              <Download className="h-3.5 w-3.5" /> Audit JSON
            </button>
          </div>
        </div>

        {/* TAB 1: OPERATIONS */}
        {subTab === "operations" && (
          <div className="space-y-6">
            {/* Autonomous Operations Control Card */}
            {autonomyStats && (
              <div className="flex flex-wrap items-center justify-between gap-4 rounded-[24px] border border-[#0F3D24]/20 bg-white p-6 shadow-[0_8px_24px_rgba(7,6,8,0.04)]">
                <div className="space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2.5">
                    <span className="inline-flex items-center gap-1.5 font-sf-display text-lg font-bold uppercase text-[#070608]">
                      <Bot className="h-5 w-5 text-[#0F3D24]" />
                      {autonomyStats.maturity_level}
                    </span>
                    <Badge tone={autonomyStats.autonomy_rate_pct >= 50 ? "emerald" : "amber"}>
                      {autonomyStats.autonomy_rate_pct}% Autonomous Coverage
                    </Badge>
                  </div>
                  <p className="text-sm text-[#4A404B]">
                    <span className="font-bold text-[#070608]">{autonomyStats.ai_autonomous_resolved}</span> resolved end-to-end by AI ·{" "}
                    <span className="font-bold text-[#070608]">{autonomyStats.ai_autonomous_escalated}</span> auto-escalated to Ops/QA ·{" "}
                    <span className="font-bold text-[#070608]">{autonomyStats.human_oversight_pending}</span> needing human oversight ·{" "}
                    <span className="font-bold text-[#0F3D24]">{autonomyStats.simulated_credits_count} wallet credits (₹{autonomyStats.simulated_credits_inr})</span> ·{" "}
                    <span className="font-bold text-[#070608]">{autonomyStats.auto_capas_opened} auto-CAPAs</span>
                  </p>
                </div>
                <button
                  type="button"
                  onClick={onRunAutopilot}
                  className="inline-flex h-11 items-center gap-2 rounded-full bg-[#070608] px-5 text-sm font-semibold text-[#FBD880] hover:bg-[#1E1A1E]"
                >
                  <Sparkles className="h-4 w-4" /> Run AI Autopilot Sweep
                </button>
              </div>
            )}

            {/* 4 Signature Sid's Farm Pastel KPI Cards */}
            <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
              {kpiEntries.map(([key, item], idx) => (
                <div
                  key={key}
                  className={`rounded-[24px] ${KPI_TINTS[idx % KPI_TINTS.length]} p-6 shadow-[0_8px_24px_rgba(7,6,8,0.03)]`}
                >
                  <div className="flex items-center justify-between text-xs font-bold uppercase tracking-wider text-[#4A404B]">
                    <span>{key.replace(/_/g, " ").replace(" pct", " %")}</span>
                    <span title={`${item.definition} (Denominator: ${item.denominator})`}>
                      <Info className="h-4 w-4 text-[#4A404B]" />
                    </span>
                  </div>
                  <div className="font-sf-display mt-3 text-4xl font-bold tabular-nums text-[#070608]">
                    {item.value}
                    {key.endsWith("_pct") ? "%" : ""}
                  </div>
                  <div className="mt-1.5 text-xs font-medium text-[#4A404B] tabular-nums">
                    of {item.denominator} total cases
                  </div>
                </div>
              ))}
            </div>

            {/* Charts */}
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              <div className="rounded-[24px] bg-white p-6 shadow-[0_8px_28px_rgba(7,6,8,0.04)]">
                <h2 className="font-sf-display text-xl font-bold uppercase text-[#070608]">
                  Incident Rate per 1,000 Exposures
                </h2>
                <p className="mt-1 text-sm text-[#6A616B]">
                  Unique cases normalized by eligible exposure (not raw interactions)
                </p>
                <div className="mt-4 h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={filteredIncidents.slice(0, 8)}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#EFECE6" />
                      <XAxis dataKey="entity_id" tick={{ fontSize: 11, fill: "#4A404B" }} />
                      <YAxis tick={{ fontSize: 11, fill: "#4A404B" }} />
                      <Tooltip />
                      <Bar dataKey="observed_rate_per_1000" name="Observed / 1k" radius={[8, 8, 0, 0]}>
                        {filteredIncidents.slice(0, 8).map((entry, idx) => (
                          <Cell
                            key={idx}
                            fill={entry.severity === "HIGH" ? "#C83E2B" : "#78AFBF"}
                          />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="rounded-[24px] bg-white p-6 shadow-[0_8px_28px_rgba(7,6,8,0.04)]">
                <h2 className="font-sf-display text-xl font-bold uppercase text-[#070608]">
                  Daily Unique Cases &amp; Eligible Exposure
                </h2>
                <p className="mt-1 text-sm text-[#6A616B]">
                  Daily unique complaint cases vs order exposure across delivery dates
                </p>
                <div className="mt-4 h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={metrics?.trends || []}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#EFECE6" />
                      <XAxis dataKey="day" tick={{ fontSize: 11, fill: "#4A404B" }} />
                      <YAxis tick={{ fontSize: 11, fill: "#4A404B" }} />
                      <Tooltip />
                      <Area
                        type="monotone"
                        dataKey="exposure"
                        name="Eligible Orders"
                        stroke="#78AFBF"
                        fill="#DFF7FF"
                      />
                      <Area
                        type="monotone"
                        dataKey="unique_cases"
                        name="Unique Cases"
                        stroke="#070608"
                        fill="#FBD880"
                        fillOpacity={0.75}
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>

            {/* Incident Table */}
            <div className="rounded-[24px] bg-white p-6 shadow-[0_8px_28px_rgba(7,6,8,0.04)]">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <h2 className="font-sf-display text-xl font-bold uppercase text-[#070608]">
                  Exposure-Normalized Incident Alerts
                </h2>
                <div className="flex gap-2">
                  {["ALL", "batch", "route", "rider"].map((t) => (
                    <button
                      key={t}
                      type="button"
                      onClick={() => setEntityFilter(t)}
                      className={`rounded-full px-3.5 py-1.5 text-xs font-semibold ${
                        entityFilter === t
                          ? "bg-[#070608] text-[#FBD880]"
                          : "border border-[#D4CFC7] bg-white text-[#4A404B]"
                      }`}
                    >
                      {t === "ALL" ? "All Entities" : t.toUpperCase()}
                    </button>
                  ))}
                </div>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-[#EFECE6] text-xs font-bold uppercase tracking-wider text-[#6A616B]">
                    <tr>
                      <th className="py-3 pr-4">Entity</th>
                      <th className="py-3 pr-4">Severity</th>
                      <th className="py-3 pr-4">Unique Cases</th>
                      <th className="py-3 pr-4">Exposure</th>
                      <th className="py-3 pr-4">Rate / 1k (95% CI)</th>
                      <th className="py-3 pr-4">Baseline</th>
                      <th className="py-3 pr-4">Status</th>
                      <th className="py-3">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#F5EEE7]">
                    {filteredIncidents.map((inc) => (
                      <tr key={String(inc.incident_id)} className="hover:bg-[#FAF9F7]">
                        <td className="py-3.5 pr-4">
                          <div className="font-mono font-bold text-[#070608]">{String(inc.entity_id)}</div>
                          <div className="text-xs uppercase text-[#6A616B]">{String(inc.entity_type)}</div>
                        </td>
                        <td className="py-3.5 pr-4">
                          <Badge tone={inc.severity === "HIGH" ? "rose" : "amber"}>{String(inc.severity)}</Badge>
                        </td>
                        <td className="py-3.5 pr-4 font-bold tabular-nums">{String(inc.unique_cases)}</td>
                        <td className="py-3.5 pr-4 tabular-nums">{String(inc.eligible_exposure)}</td>
                        <td className="py-3.5 pr-4 tabular-nums">
                          <span className="font-semibold">{String(inc.observed_rate_per_1000)}</span>{" "}
                          <span className="text-xs text-[#6A616B]">
                            [{String(inc.ci_low)}–{String(inc.ci_high)}]
                          </span>
                        </td>
                        <td className="py-3.5 pr-4 tabular-nums">{String(inc.baseline_rate_per_1000)}</td>
                        <td className="py-3.5 pr-4">
                          <Badge tone={inc.status === "CLOSED" ? "emerald" : "neutral"}>{String(inc.status)}</Badge>
                        </td>
                        <td className="py-3.5">
                          <button
                            type="button"
                            onClick={() => {
                              setSelectedIncId(String(inc.incident_id));
                              setSubTab("investigation");
                            }}
                            className="rounded-full border border-[#070608] px-3.5 py-1.5 text-xs font-semibold text-[#070608] hover:bg-[#070608] hover:text-white"
                          >
                            Investigate
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {policyKb.length > 0 && (
              <div className="rounded-[24px] bg-white p-6 shadow-[0_8px_28px_rgba(7,6,8,0.04)]">
                <div className="flex items-center justify-between">
                  <h2 className="flex items-center gap-2 font-sf-display text-xl font-bold uppercase text-[#070608]">
                    Sid&apos;s Farm Care Policy Knowledge Base ({policyKb.length})
                  </h2>
                  <Badge tone="sky">CONCIERGE GROUNDING</Badge>
                </div>
                <p className="mt-1 text-sm text-[#4A404B]">
                  Live SOP clauses retrieved during streaming intake and fed into Gemini / concierge responses.
                </p>
                <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
                  {policyKb.map((kb) => (
                    <div key={kb.kb_id} className="rounded-2xl border border-[#EFECE6] bg-[#FAF9F7] p-4">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-xs font-bold text-[#070608]">{kb.kb_id}</span>
                        {kb.max_auto_credit_inr && (
                          <Badge tone="emerald">Auto-Credit ≤ ₹{kb.max_auto_credit_inr}</Badge>
                        )}
                      </div>
                      <div className="mt-1 text-sm font-bold text-[#070608]">{kb.title}</div>
                      <p className="mt-1 text-xs leading-relaxed text-[#4A404B]">{kb.summary}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {/* TAB 2: QA REVIEW */}
        {subTab === "qa_review" && (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-[340px_1fr]">
            <div className="rounded-[24px] bg-white p-5 shadow-xs">
              <div className="flex items-center justify-between">
                <h2 className="font-sf-display text-lg font-bold uppercase text-[#070608]">Food-Safety &amp; QA Queue</h2>
                <Badge tone="rose">{qaCases.length}</Badge>
              </div>
              <div className="mt-4 space-y-2.5">
                {qaCases.map((c) => {
                  const cid = String(c.case_id);
                  const active = cid === activeQaCase?.case_id;
                  return (
                    <button
                      key={cid}
                      type="button"
                      onClick={() => setSelectedQaCaseId(cid)}
                      className={`w-full rounded-2xl border p-3.5 text-left text-sm ${
                        active ? "border-[#070608] bg-[#FBD880]/25" : "border-[#EFECE6] hover:bg-[#FAF9F7]"
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-mono text-xs font-bold text-[#070608]">{cid}</span>
                        <Badge tone="rose">{String(c.ai_urgency || "P0")}</Badge>
                      </div>
                      <p className="mt-1.5 line-clamp-2 text-[#4A404B]">{String(c.latest_complaint_text || "")}</p>
                    </button>
                  );
                })}
                {qaCases.length === 0 && (
                  <p className="text-sm text-[#6A616B]">No urgent QA cases in queue.</p>
                )}
              </div>
            </div>

            <div className="rounded-[24px] bg-white p-6 shadow-xs">
              {!activeQaCase ? (
                <p className="text-sm text-[#6A616B]">Select a QA case to record a human-authored QA conclusion.</p>
              ) : (
                <div className="space-y-5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h2 className="font-mono text-lg font-bold text-[#070608]">
                        {String(activeQaCase.case_id)}
                      </h2>
                      <p className="text-sm text-[#6A616B]">
                        Human QA Review (AI cannot author or close QA conclusions)
                      </p>
                    </div>
                    {opsRole !== "qa_reviewer" && (
                      <Badge tone="amber">Switch role to QA Reviewer to submit</Badge>
                    )}
                  </div>
                  <div className="rounded-2xl bg-[#F5EEE7] p-4 text-sm text-[#070608]">
                    <span className="font-bold">Customer Claim: </span>
                    {String(activeQaCase.latest_complaint_text || "")}
                  </div>
                  <div className="space-y-2.5 text-sm">
                    <div className="font-bold text-[#070608]">QA Verification Checklist</div>
                    {Object.entries(qaChecks).map(([k, v]) => (
                      <label key={k} className="flex items-center gap-2.5 text-[#4A404B]">
                        <input
                          type="checkbox"
                          checked={v}
                          onChange={(e) => setQaChecks({ ...qaChecks, [k]: e.target.checked })}
                        />
                        <span className="capitalize">{k.replace(/_/g, " ")}</span>
                      </label>
                    ))}
                  </div>
                  <div>
                    <label className="text-sm font-bold text-[#070608]">Finding Status</label>
                    <select
                      value={qaFinding}
                      onChange={(e) => setQaFinding(e.target.value)}
                      className="mt-1.5 h-11 w-full max-w-sm rounded-xl border border-[#D4CFC7] px-3.5 text-sm"
                    >
                      <option value="CONFIRMED_DEFECT">CONFIRMED_DEFECT</option>
                      <option value="NOT_SUBSTANTIATED">NOT_SUBSTANTIATED</option>
                      <option value="MORE_EVIDENCE_REQUIRED">MORE_EVIDENCE_REQUIRED</option>
                      <option value="SAFE_TO_CLOSE">SAFE_TO_CLOSE</option>
                    </select>
                  </div>
                  <div>
                    <label className="text-sm font-bold text-[#070608]">Human QA Conclusion Notes</label>
                    <textarea
                      rows={3}
                      value={qaNotes}
                      onChange={(e) => setQaNotes(e.target.value)}
                      placeholder="Enter physical/lab/retention-sample findings..."
                      className="mt-1.5 w-full rounded-2xl border border-[#D4CFC7] p-3.5 text-sm"
                    />
                  </div>
                  <button
                    type="button"
                    disabled={opsRole !== "qa_reviewer" || !qaNotes.trim()}
                    onClick={async () => {
                      await onRecordQaConclusion(String(activeQaCase.case_id), {
                        finding_status: qaFinding,
                        checklist: qaChecks,
                        conclusion_notes: qaNotes,
                      });
                      setQaNotes("");
                    }}
                    className="inline-flex h-11 items-center gap-2 rounded-full bg-[#070608] px-6 text-sm font-semibold text-[#FBD880] hover:bg-[#1E1A1E] disabled:opacity-40"
                  >
                    <ShieldCheck className="h-4 w-4" /> Record Human QA Conclusion
                  </button>
                </div>
              )}
            </div>
          </div>
        )}

        {/* TAB 3: INCIDENT INVESTIGATION */}
        {subTab === "investigation" && (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-[340px_1fr]">
            <div className="rounded-[24px] bg-white p-5 shadow-xs">
              <h2 className="font-sf-display text-lg font-bold uppercase text-[#070608]">Active Incidents</h2>
              <div className="mt-4 space-y-2.5">
                {incidents.map((inc) => {
                  const iid = String(inc.incident_id);
                  const active = iid === activeInc?.incident_id;
                  return (
                    <button
                      key={iid}
                      type="button"
                      onClick={() => setSelectedIncId(iid)}
                      className={`w-full rounded-2xl border p-3.5 text-left text-sm ${
                        active ? "border-[#070608] bg-[#FBD880]/25" : "border-[#EFECE6] hover:bg-[#FAF9F7]"
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-mono text-xs font-bold text-[#070608]">{String(inc.entity_id)}</span>
                        <Badge tone={inc.severity === "HIGH" ? "rose" : "amber"}>{String(inc.severity)}</Badge>
                      </div>
                      <div className="mt-1.5 text-xs text-[#6A616B]">
                        {String(inc.unique_cases)} cases / {String(inc.eligible_exposure)} exp · {String(inc.status)}
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="space-y-5">
              {!activeInc ? (
                <div className="rounded-[24px] bg-white p-6 text-sm text-[#6A616B]">
                  Select an incident to investigate.
                </div>
              ) : (
                <div className="space-y-5 rounded-[24px] bg-white p-6 shadow-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h2 className="font-mono text-lg font-bold text-[#070608]">
                        {String(activeInc.incident_id)}
                      </h2>
                      <p className="mt-1 text-sm text-[#4A404B]">{String(activeInc.rationale || "")}</p>
                    </div>
                    <Badge tone={activeInc.disposition ? "emerald" : "amber"}>
                      {String(activeInc.disposition || activeInc.status)}
                    </Badge>
                  </div>

                  <div className="rounded-2xl bg-[#DFF7FF] p-4 text-sm">
                    <div className="font-bold text-[#070608]">
                      Contributing Unique Cases ({((activeInc.affected_case_ids as string[]) || []).length})
                    </div>
                    <div className="mt-2 flex flex-wrap gap-2">
                      {((activeInc.affected_case_ids as string[]) || []).slice(0, 12).map((cid) => (
                        <span key={cid} className="rounded-full bg-white px-3 py-1 font-mono text-xs font-semibold text-[#070608]">
                          {cid}
                        </span>
                      ))}
                    </div>
                  </div>

                  <div className="grid grid-cols-1 items-end gap-3 sm:grid-cols-[1fr_auto]">
                    <div>
                      <label className="text-sm font-bold text-[#070608]">Investigation Owner</label>
                      <input
                        value={ownerInput}
                        onChange={(e) => setOwnerInput(e.target.value)}
                        className="mt-1.5 h-11 w-full rounded-xl border border-[#D4CFC7] px-3.5 text-sm"
                      />
                    </div>
                    <button
                      type="button"
                      onClick={() => onAssignIncident(String(activeInc.incident_id), ownerInput)}
                      className="inline-flex h-11 items-center gap-2 rounded-full border border-[#070608] px-5 text-sm font-semibold text-[#070608] hover:bg-[#070608] hover:text-white"
                    >
                      <UserPlus className="h-4 w-4" /> Assign Owner
                    </button>
                  </div>

                  <div className="space-y-3 border-t border-[#EFECE6] pt-4">
                    <div className="text-sm font-bold text-[#070608]">Add Investigation Note</div>
                    <input
                      value={hypothesisInput}
                      onChange={(e) => setHypothesisInput(e.target.value)}
                      placeholder="Working hypothesis (e.g. cold-chain seal temperature excursion)"
                      className="h-11 w-full rounded-xl border border-[#D4CFC7] px-3.5 text-sm"
                    />
                    <div className="flex gap-2.5">
                      <input
                        value={noteInput}
                        onChange={(e) => setNoteInput(e.target.value)}
                        placeholder="Evidence note..."
                        className="h-11 flex-1 rounded-xl border border-[#D4CFC7] px-3.5 text-sm"
                      />
                      <button
                        type="button"
                        disabled={!noteInput.trim()}
                        onClick={async () => {
                          await onAddIncidentNote(String(activeInc.incident_id), hypothesisInput, noteInput);
                          setNoteInput("");
                        }}
                        className="h-11 rounded-full bg-[#070608] px-5 text-sm font-semibold text-white disabled:opacity-40"
                      >
                        Save Note
                      </button>
                    </div>
                  </div>

                  <div className="space-y-3 border-t border-[#EFECE6] pt-4">
                    <div className="text-sm font-bold text-[#070608]">Record Human Disposition</div>
                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                      <select
                        value={dispositionChoice}
                        onChange={(e) => setDispositionChoice(e.target.value)}
                        className="h-11 rounded-xl border border-[#D4CFC7] px-3.5 text-sm"
                      >
                        <option value="CONFIRMED_OPERATIONAL_ISSUE">CONFIRMED_OPERATIONAL_ISSUE</option>
                        <option value="NOT_SUBSTANTIATED">NOT_SUBSTANTIATED</option>
                        <option value="MORE_EVIDENCE_REQUIRED">MORE_EVIDENCE_REQUIRED</option>
                        <option value="QA_ESCALATED">QA_ESCALATED</option>
                        <option value="CLOSED_WITH_MONITORING">CLOSED_WITH_MONITORING</option>
                      </select>
                      <input
                        value={dispositionNote}
                        onChange={(e) => setDispositionNote(e.target.value)}
                        placeholder="Disposition justification..."
                        className="h-11 rounded-xl border border-[#D4CFC7] px-3.5 text-sm"
                      />
                    </div>
                    <div className="flex flex-wrap gap-3">
                      <button
                        type="button"
                        disabled={!dispositionNote.trim()}
                        onClick={async () => {
                          await onRecordDisposition(
                            String(activeInc.incident_id),
                            dispositionChoice,
                            dispositionNote
                          );
                          setDispositionNote("");
                        }}
                        className="inline-flex h-11 items-center gap-2 rounded-full bg-[#070608] px-6 text-sm font-semibold text-[#FBD880] hover:bg-[#1E1A1E] disabled:opacity-40"
                      >
                        <ClipboardList className="h-4 w-4" /> Record Disposition
                      </button>
                      <button
                        type="button"
                        onClick={() => onOpenCapa(activeInc)}
                        className="inline-flex h-11 items-center gap-2 rounded-full border border-[#070608] px-5 text-sm font-semibold text-[#070608] hover:bg-[#F5EEE7]"
                      >
                        <Wrench className="h-4 w-4" /> Open CAPA
                      </button>
                    </div>
                  </div>
                </div>
              )}

              {capas.length > 0 && (
                <div className="rounded-[24px] bg-white p-5 shadow-xs">
                  <h3 className="font-sf-display text-base font-bold uppercase text-[#070608]">
                    CAPA Actions ({capas.length})
                  </h3>
                  <div className="mt-3 space-y-2.5">
                    {capas.map((cp) => (
                      <div key={String(cp.capa_id)} className="flex items-center justify-between rounded-2xl bg-[#FAF9F7] p-3.5 text-sm">
                        <div>
                          <span className="font-mono font-bold">{String(cp.entity_id)}</span>
                          <span className="ml-2 text-[#4A404B]">{String(cp.containment_action)}</span>
                        </div>
                        <div className="flex items-center gap-2.5">
                          <Badge tone={cp.status === "VERIFIED_CLOSED" ? "emerald" : "amber"}>
                            {String(cp.status)}
                          </Badge>
                          {cp.status !== "VERIFIED_CLOSED" && opsRole === "qa_reviewer" && (
                            <button
                              type="button"
                              onClick={() => onCloseCapa(Number(cp.capa_id))}
                              className="rounded-full bg-[#0F3D24] px-3 py-1 text-xs font-semibold text-white"
                            >
                              Verify Close
                            </button>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        )}

        {/* TAB 4: POLICY GOVERNANCE, TELEMETRY & BENCHMARK */}
        {subTab === "governance" && (
          <div className="space-y-6">
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              {/* Live Runtime & Storage Telemetry */}
              <div className="rounded-[24px] bg-white p-6 shadow-[0_8px_28px_rgba(7,6,8,0.04)]">
                <div className="flex items-center justify-between">
                  <h2 className="flex items-center gap-2 font-sf-display text-xl font-bold uppercase text-[#070608]">
                    <Gauge className="h-5 w-5 text-[#78AFBF]" /> Runtime &amp; Storage Health
                  </h2>
                  <Badge tone="emerald">LIVE TELEMETRY</Badge>
                </div>
                {runtimeMetrics ? (
                  <div className="mt-4 space-y-4">
                    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                      <div className="rounded-2xl bg-[#FAF9F7] p-3.5">
                        <div className="text-[11px] font-bold uppercase text-[#6A616B]">Requests</div>
                        <div className="mt-1 font-sf-display text-2xl font-bold text-[#070608] tabular-nums">
                          {runtimeMetrics.runtime.requests_total}
                        </div>
                      </div>
                      <div className="rounded-2xl bg-[#DFF7FF]/70 p-3.5">
                        <div className="text-[11px] font-bold uppercase text-[#0B4F6C]">p95 Latency</div>
                        <div className="mt-1 whitespace-nowrap font-sf-display text-2xl font-bold text-[#070608] tabular-nums">
                          {Math.round(runtimeMetrics.runtime.p95_latency_ms)} <span className="text-base font-semibold">ms</span>
                        </div>
                      </div>
                      <div className="rounded-2xl bg-[#F5EEE7] p-3.5">
                        <div className="text-[11px] font-bold uppercase text-[#4A404B]">4xx Errors</div>
                        <div className="mt-1 font-sf-display text-2xl font-bold text-[#070608] tabular-nums">
                          {runtimeMetrics.runtime.errors_4xx}
                        </div>
                      </div>
                      <div className="rounded-2xl bg-[#D8EDE2] p-3.5">
                        <div className="text-[11px] font-bold uppercase text-[#0F3D24]">5xx Errors</div>
                        <div className="mt-1 font-sf-display text-2xl font-bold text-[#0F3D24] tabular-nums">
                          {runtimeMetrics.runtime.errors_5xx}
                        </div>
                      </div>
                    </div>
                    <div className="flex flex-wrap gap-2 text-xs text-[#4A404B]">
                      <span className="rounded-full bg-[#FAF9F7] px-3 py-1 font-mono">
                        Cases: {runtimeMetrics.storage.cases}
                      </span>
                      <span className="rounded-full bg-[#FAF9F7] px-3 py-1 font-mono">
                        Interactions: {runtimeMetrics.storage.interactions}
                      </span>
                      <span className="rounded-full bg-[#FAF9F7] px-3 py-1 font-mono">
                        Sessions: {runtimeMetrics.storage.sessions}
                      </span>
                      <span className="rounded-full bg-[#FAF9F7] px-3 py-1 font-mono">
                        Agent Runs: {runtimeMetrics.storage.agent_runs}
                      </span>
                      <span className="rounded-full bg-[#FAF9F7] px-3 py-1 font-mono">
                        QA Conclusions: {runtimeMetrics.storage.qa_conclusions}
                      </span>
                    </div>
                  </div>
                ) : (
                  <p className="mt-3 text-sm text-[#6A616B]">Runtime metrics unavailable.</p>
                )}
              </div>

              {/* Held-out Synthetic Benchmark */}
              <div className="rounded-[24px] bg-white p-6 shadow-[0_8px_28px_rgba(7,6,8,0.04)]">
                <div className="flex items-center justify-between">
                  <h2 className="flex items-center gap-2 font-sf-display text-xl font-bold uppercase text-[#070608]">
                    <Cpu className="h-5 w-5 text-[#78AFBF]" /> Held-Out Evaluation Benchmark
                  </h2>
                  <Badge tone="sky">SYNTHETIC V3</Badge>
                </div>
                {benchmarkReport && benchmarkReport.baselines ? (
                  <div className="mt-4 space-y-4">
                    {(() => {
                      const baselines = benchmarkReport.baselines as Record<string, Record<string, unknown>>;
                      const v3 = baselines.resolveiq_v3_pipeline || {};
                      const kw = baselines.keyword_baseline || {};
                      const inc = (benchmarkReport.incident_detection as Record<string, unknown>) || {};
                      return (
                        <>
                          <div className="grid grid-cols-3 gap-3">
                            <div className="rounded-2xl bg-[#D8EDE2] p-3.5">
                              <div className="text-[11px] font-bold uppercase text-[#0F3D24]">Pipeline Macro F1</div>
                              <div className="mt-1 font-sf-display text-2xl font-bold text-[#0F3D24] tabular-nums">
                                {Number(v3.macro_f1 || 0).toFixed(3)}
                              </div>
                              <div className="text-[11px] text-[#0F3D24]/80">
                                vs Keyword {Number(kw.macro_f1 || 0).toFixed(3)}
                              </div>
                            </div>
                            <div className="rounded-2xl bg-[#FCE4DF]/75 p-3.5">
                              <div className="text-[11px] font-bold uppercase text-[#8E2416]">P0 Safety Recall</div>
                              <div className="mt-1 font-sf-display text-2xl font-bold text-[#8E2416] tabular-nums">
                                {(Number(benchmarkReport.adversarial_p0_safety_recall || 0) * 100).toFixed(0)}%
                              </div>
                              <div className="text-[11px] text-[#8E2416]/80">Adversarial stress</div>
                            </div>
                            <div className="rounded-2xl bg-[#FBD880]/35 p-3.5">
                              <div className="text-[11px] font-bold uppercase text-[#332502]">Planted Signal</div>
                              <div className="mt-1 font-sf-display text-2xl font-bold text-[#070608] tabular-nums">
                                {(Number(inc.planted_recall || 0) * 100).toFixed(0)}%
                              </div>
                              <div className="text-[11px] text-[#4A404B]">
                                Neg. false-pos: {String(inc.negative_controls_escalated ?? 0)}
                              </div>
                            </div>
                          </div>
                          <p className="text-xs text-[#6A616B]">
                            Evaluated on {String(benchmarkReport.test_initial_cases || 0)} held-out test cases ·{" "}
                            {String(benchmarkReport.disclaimer || "")}
                          </p>
                        </>
                      );
                    })()}
                  </div>
                ) : (
                  <p className="mt-3 text-sm text-[#6A616B]">No held-out benchmark report loaded yet.</p>
                )}
              </div>
            </div>

            {/* Policy Version Governance */}
            <div className="rounded-[24px] bg-white p-6 shadow-[0_8px_28px_rgba(7,6,8,0.04)]">
              <div className="flex items-center justify-between">
                <h2 className="flex items-center gap-2 font-sf-display text-xl font-bold uppercase text-[#070608]">
                  <Scale className="h-5 w-5 text-[#78AFBF]" /> Policy Version Governance
                </h2>
                <Badge tone="amber">DEMO_POLICY_ONLY</Badge>
              </div>
              <p className="mt-1 text-sm text-[#4A404B]">
                Tracks active synthetic demo rules vs unapproved external policy diffs. Autonomous refunds remain strictly disabled.
              </p>
              <div className="mt-4 overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-[#EFECE6] text-xs font-bold uppercase tracking-wider text-[#6A616B]">
                    <tr>
                      <th className="py-3 pr-4">Policy ID &amp; Name</th>
                      <th className="py-3 pr-4">Status</th>
                      <th className="py-3 pr-4">Effective From</th>
                      <th className="py-3">Owner &amp; Source Reference</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#F5EEE7]">
                    {policyVersions.map((pv) => (
                      <tr key={String(pv.policy_version_id)}>
                        <td className="py-3.5 pr-4">
                          <div className="font-mono font-bold text-[#070608]">
                            {String(pv.policy_version_id)}
                          </div>
                          <div className="text-xs text-[#4A404B]">{String(pv.policy_name)}</div>
                        </td>
                        <td className="py-3.5 pr-4">
                          <Badge tone={pv.status === "DEMO_ONLY" ? "emerald" : "amber"}>
                            {String(pv.status)}
                          </Badge>
                        </td>
                        <td className="py-3.5 pr-4 text-xs text-[#6A616B]">
                          {String(pv.effective_from || pv.created_at_utc || "").slice(0, 16)}
                        </td>
                        <td className="py-3.5 text-sm text-[#4A404B]">
                          <div>{String(pv.source_and_owner || "")}</div>
                          {Boolean(pv.source_document_ref) && (
                            <div className="mt-0.5 font-mono text-[11px] text-[#6A616B]">
                              {String(pv.source_document_ref)} · #{String(pv.content_hash || "")}
                            </div>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {policyKb.length > 0 && (
              <div className="rounded-[24px] bg-white p-6 shadow-[0_8px_28px_rgba(7,6,8,0.04)]">
                <div className="flex items-center justify-between">
                  <h2 className="flex items-center gap-2 font-sf-display text-xl font-bold uppercase text-[#070608]">
                    Sid&apos;s Farm Care Policy Knowledge Base ({policyKb.length})
                  </h2>
                  <Badge tone="sky">CONCIERGE GROUNDING</Badge>
                </div>
                <p className="mt-1 text-sm text-[#4A404B]">
                  Live SOP clauses retrieved during streaming intake and fed into Gemini / concierge responses.
                </p>
                <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
                  {policyKb.map((kb) => (
                    <div key={kb.kb_id} className="rounded-2xl border border-[#EFECE6] bg-[#FAF9F7] p-4">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-xs font-bold text-[#070608]">{kb.kb_id}</span>
                        {kb.max_auto_credit_inr && (
                          <Badge tone="emerald">Auto-Credit ≤ ₹{kb.max_auto_credit_inr}</Badge>
                        )}
                      </div>
                      <div className="mt-1 text-sm font-bold text-[#070608]">{kb.title}</div>
                      <p className="mt-1 text-xs leading-relaxed text-[#4A404B]">{kb.summary}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
