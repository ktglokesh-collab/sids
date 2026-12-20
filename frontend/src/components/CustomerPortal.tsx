import React, { useMemo, useRef, useState } from "react";
import {
  CheckCircle2,
  ChevronDown,
  FlaskConical,
  ImagePlus,
  Loader2,
  MessageSquare,
  Paperclip,
  PhoneCall,
  Plus,
  RefreshCw,
  Send,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Wallet,
  WifiOff,
  X,
} from "lucide-react";
import {
  ChatSessionSummary,
  Customer360,
  CustomerAccount,
  SimulatedRemedy,
  ThinkingStep,
} from "../api";
import { Badge, Modal } from "./ui";

const QUICK_STARTS = [
  { label: "Leaking pouch (Te-En)", text: "Milk pouch leak ayindi, order 12345 lo one packet only." },
  { label: "Sour milk (Telugu)", text: "పాలు విరిగిపోయాయి, వాసన వస్తోంది. దయచేసి చూడండి." },
  { label: "Missed delivery (Hinglish)", text: "Aaj subah doodh nahi aaya, missed delivery." },
  { label: "Food safety cue", text: "Found a small plastic piece inside my milk packet today." },
  { label: "Pause subscription", text: "Hi, I want to pause my subscription for 2 days next week." },
];

export function CustomerPortal({
  customers,
  activeCustId,
  onSelectCustomer,
  cust360,
  sessions,
  activeSessionId,
  onSelectSession,
  chatHistory,
  thinkingSteps,
  chatMsg,
  setChatMsg,
  selectedOrderId,
  setSelectedOrderId,
  onSendChat,
  onNewConversation,
  onStartScenario,
  onRequestHandoff,
  onCreateAccount,
  busy,
  offlineError,
}: {
  customers: CustomerAccount[];
  activeCustId: string;
  onSelectCustomer: (id: string) => void;
  cust360: Customer360 | null;
  sessions: ChatSessionSummary[];
  activeSessionId: string | null;
  onSelectSession: (sessionId: string) => void;
  chatHistory: Array<{ who: "user" | "bot"; text: string; image?: string; meta?: Record<string, unknown>; error?: boolean }>;
  thinkingSteps: ThinkingStep[];
  chatMsg: string;
  setChatMsg: (v: string) => void;
  selectedOrderId: string;
  setSelectedOrderId: (v: string) => void;
  onSendChat: (e: React.FormEvent, imageBase64?: string) => void;
  onNewConversation: () => void;
  onStartScenario: (targetCustomerId: string, presetMessage: string) => Promise<void>;
  onRequestHandoff: (caseId: string) => Promise<void>;
  onCreateAccount: (form: {
    display_name: string;
    city: string;
    area: string;
    preferred_language: string;
    product_id: string;
    quantity: number;
  }) => Promise<void>;
  busy: boolean;
  offlineError: string | null;
}) {
  const [showNewModal, setShowNewModal] = useState(false);
  const [imagePreview, setImagePreview] = useState<string | undefined>(undefined);
  const [handoffBusy, setHandoffBusy] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  const [newForm, setNewForm] = useState({
    display_name: "",
    city: "Hyderabad",
    area: "Gachibowli",
    preferred_language: "en",
    product_id: "MILK_COW_1L",
    quantity: 2,
  });

  const latestCase = useMemo(() => cust360?.prior_cases?.[0] || null, [cust360]);

  function handleFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0];
    if (!f) return;
    if (f.size > 5 * 1024 * 1024) {
      alert("Image exceeds 5 MB limit.");
      return;
    }
    const reader = new FileReader();
    reader.onload = () => setImagePreview(String(reader.result || ""));
    reader.readAsDataURL(f);
  }

  function submitChat(e: React.FormEvent) {
    e.preventDefault();
    if (!chatMsg.trim() || busy) return;
    const img = imagePreview;
    setImagePreview(undefined);
    if (fileRef.current) fileRef.current.value = "";
    onSendChat(e, img);
  }

  return (
    <div className="min-h-0 flex-1 overflow-y-auto bg-white">
      {/* HERO SECTION: Clean Sid's Farm Editorial Layout + Phone Device inside Organic Sky-Blue Blob */}
      <div className="mx-auto grid max-w-7xl grid-cols-1 items-center gap-12 px-5 py-8 md:grid-cols-[minmax(0,1fr)_430px] md:px-10 md:py-12">
        {/* LEFT COLUMN */}
        <section className="hidden min-w-0 space-y-8 md:block">
          <div>
            <div className="inline-flex items-center gap-2 rounded-full bg-[#FBD880]/45 px-4 py-1.5 text-xs font-bold tracking-wide text-[#332502]">
              <span className="h-2 w-2 rounded-full bg-[#070608]" />
              SID&apos;S FARM CARE — CONCEPT DEMO · SYNTHETIC DATA
            </div>
            <h1 className="font-sf-display mt-5 text-4xl font-bold uppercase leading-[1.08] tracking-wide text-[#070608] lg:text-[46px]">
              MILK THAT&apos;S TESTED FOR SAFETY — SUPPORTED WITH CARE.
            </h1>
            <p className="mt-4 max-w-xl text-base leading-relaxed text-[#4A404B]">
              Write naturally in English, తెలుగు, हिन्दी, Roman Telugu, or Hinglish. Your exact
              complaint wording is preserved, matched against verified order &amp; delivery facts,
              and escalated directly to human specialists whenever needed.
            </p>
          </div>

          {/* Sid's Farm Numbered Organic Pebbles (1, 2, 3) */}
          <div className="grid grid-cols-3 gap-6 pt-1">
            <div className="space-y-2">
              <span className="inline-flex h-8 w-10 items-center justify-center rounded-[45%_55%_60%_40%] bg-[#FBD880] font-sf-display text-sm font-bold text-[#070608]">
                1
              </span>
              <div className="text-sm font-bold text-[#070608]">Original text kept</div>
              <p className="text-sm leading-snug text-[#6A616B]">
                No silent rewrites across Telugu, Hindi, or mixed scripts.
              </p>
            </div>
            <div className="space-y-2">
              <span className="inline-flex h-8 w-10 items-center justify-center rounded-[55%_45%_40%_60%] bg-[#DFF7FF] font-sf-display text-sm font-bold text-[#070608]">
                2
              </span>
              <div className="text-sm font-bold text-[#070608]">Verified order link</div>
              <p className="text-sm leading-snug text-[#6A616B]">
                Matches exact order, batch, route &amp; delivery timestamps.
              </p>
            </div>
            <div className="space-y-2">
              <span className="inline-flex h-8 w-10 items-center justify-center rounded-[40%_60%_55%_45%] bg-[#D8EDE2] font-sf-display text-sm font-bold text-[#070608]">
                3
              </span>
              <div className="text-sm font-bold text-[#070608]">Instant wallet help &amp; QA</div>
              <p className="text-sm leading-snug text-[#6A616B]">
                Clean verified misses simulate wallet credit; safety cues route straight to QA.
              </p>
            </div>
          </div>

          {/* Quick-Start Pill Buttons (Sid's Farm 1px charcoal outline style) */}
          <div className="border-t border-[#ECEAE4] pt-6">
            <h2 className="text-xs font-bold uppercase tracking-widest text-[#6A616B]">
              Try a complaint scenario
            </h2>
            <div className="mt-3 flex flex-wrap gap-2.5">
              <button
                type="button"
                onClick={() =>
                  onStartScenario(
                    "CUST-DEMO-CLEAN",
                    "My morning A2 milk order ORD-DEMO-CLEAN-2 did not arrive today, please refund to my wallet."
                  )
                }
                className="inline-flex items-center gap-1.5 rounded-full border border-[#0F3D24]/35 bg-[#D8EDE2] px-4 py-2 text-sm font-semibold text-[#0F3D24] transition hover:border-[#0F3D24] hover:bg-[#c8e6d5]"
              >
                <Wallet className="h-3.5 w-3.5" /> Simulated Refund (Clean Account)
              </button>
              {QUICK_STARTS.map((q) => (
                <button
                  key={q.label}
                  type="button"
                  onClick={() => setChatMsg(q.text)}
                  className="rounded-full border border-[#070608]/35 bg-white px-4 py-2 text-sm font-medium text-[#070608] transition hover:border-[#070608] hover:bg-[#FBD880]/30"
                >
                  {q.label}
                </button>
              ))}
            </div>
          </div>

          {/* Latest Case Status + Demo Account Selector */}
          <div className="grid grid-cols-1 gap-6 border-t border-[#ECEAE4] pt-6 lg:grid-cols-2">
            <div>
              <div className="flex items-center justify-between">
                <h2 className="text-xs font-bold uppercase tracking-widest text-[#6A616B]">
                  Latest case status
                </h2>
                {latestCase && (
                  <Badge tone={latestCase.status === "RESOLVED" ? "emerald" : latestCase.status === "ESCALATED" ? "rose" : "amber"}>
                    {latestCase.status}
                  </Badge>
                )}
              </div>
              {latestCase ? (
                <div className="mt-2.5 space-y-2">
                  <div className="flex items-center justify-between text-sm">
                    <span className="font-mono font-bold text-[#070608]">{latestCase.case_id}</span>
                    <span className="text-[#6A616B]">{latestCase.created_at_ist.slice(0, 10)}</span>
                  </div>
                  <p className="line-clamp-2 text-sm text-[#4A404B]">{latestCase.latest_text}</p>
                  {latestCase.status !== "ESCALATED" && latestCase.status !== "RESOLVED" && (
                    <button
                      type="button"
                      disabled={handoffBusy}
                      onClick={async () => {
                        setHandoffBusy(true);
                        try {
                          await onRequestHandoff(latestCase.case_id);
                        } finally {
                          setHandoffBusy(false);
                        }
                      }}
                      className="inline-flex items-center gap-2 rounded-full border border-[#070608] px-4 py-1.5 text-sm font-semibold text-[#070608] hover:bg-[#070608] hover:text-white"
                    >
                      <PhoneCall className="h-3.5 w-3.5" />
                      {handoffBusy ? "Requesting..." : "Request Human Agent"}
                    </button>
                  )}
                </div>
              ) : (
                <p className="mt-2 text-sm text-[#6A616B]">No active cases yet.</p>
              )}
            </div>

            <div className="min-w-0">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <label htmlFor="demo-customer-select" className="block text-xs font-bold uppercase tracking-widest text-[#6A616B]">
                  Demo customer session
                </label>
                <div className="flex flex-wrap items-center gap-1.5">
                  {(cust360?.simulated_wallet_balance_inr || 0) > 0 && (
                    <span className="inline-flex shrink-0 whitespace-nowrap items-center gap-1 rounded-full bg-[#D8EDE2] px-2.5 py-1 text-xs font-bold text-[#0F3D24]">
                      <Wallet className="h-3 w-3 shrink-0" /> ₹{Number(cust360?.simulated_wallet_balance_inr).toFixed(0)} Wallet
                    </span>
                  )}
                  <button
                    type="button"
                    onClick={() => setShowNewModal(true)}
                    className="inline-flex shrink-0 whitespace-nowrap items-center gap-1 rounded-full bg-[#070608] px-3 py-1 text-xs font-semibold text-[#FBD880] hover:bg-[#1E1A1E]"
                  >
                    <Plus className="h-3.5 w-3.5" /> New Account
                  </button>
                </div>
              </div>
              <select
                id="demo-customer-select"
                value={activeCustId}
                onChange={(e) => onSelectCustomer(e.target.value)}
                className="mt-2.5 h-11 w-full min-w-0 truncate rounded-xl border border-[#D4CFC7] bg-white px-3.5 text-sm font-medium text-[#070608] focus:border-[#070608] focus:outline-none"
              >
                {customers.slice(0, 30).map((c) => (
                  <option key={c.customer_id} value={c.customer_id}>
                    {c.display_name} — {c.area || c.city} ({c.preferred_language})
                  </option>
                ))}
              </select>
            </div>
          </div>
        </section>

        {/* RIGHT COLUMN: Phone Device inside Sid's Farm Organic Pastel Blue Blob */}
        <section className="relative mx-auto w-full max-w-[440px]">
          {/* Organic Sid's Farm Sky-Blue Blob Backdrop (Desktop only) */}
          <div
            aria-hidden="true"
            className="pointer-events-none absolute -inset-4 hidden rounded-[52%_48%_46%_54%/44%_52%_48%_56%] bg-[#DFF7FF] md:block"
          />
          {/* Subtle Sun Doodle matching Sid's Farm Hero */}
          <svg
            aria-hidden="true"
            viewBox="0 0 64 64"
            className="pointer-events-none absolute -right-4 -top-6 hidden h-16 w-16 text-[#070608]/80 md:block"
            fill="none"
          >
            <circle cx="34" cy="34" r="11" stroke="currentColor" strokeWidth="1.5" />
            <path
              d="M34 15V9M48 20L53 15M53 34H59M20 20L15 15M15 34H9"
              stroke="currentColor"
              strokeWidth="1.5"
              strokeLinecap="round"
            />
          </svg>

          {/* Phone Device Frame (Desktop) / Full-Screen Chat (Mobile) */}
          <div className="relative z-10 mx-auto flex h-[calc(100vh-115px)] min-h-[560px] max-h-[710px] w-full max-w-[390px] flex-col overflow-hidden bg-white md:rounded-[38px] md:border-[8px] md:border-[#070608] md:shadow-[0_24px_60px_rgba(7,6,8,0.16)]">
            {/* Phone Header */}
            <div className="border-b border-[#EFECE6] bg-white px-4 pb-3 pt-3">
              <div className="mx-auto mb-2.5 hidden h-1.5 w-16 rounded-full bg-[#E5E2DC] md:block" />
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div className="relative flex h-10 w-10 items-center justify-center rounded-full bg-[#070608] text-sm font-bold text-[#FBD880]">
                    SF
                  </div>
                  <div>
                    <div className="text-[15px] font-bold text-[#070608]">Sid&apos;s Farm Care</div>
                    <div className="text-xs font-medium text-[#6A616B]">
                      Concept Demo · Synthetic Data
                    </div>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={onNewConversation}
                  title="Start new conversation"
                  className="inline-flex h-9 items-center gap-1.5 rounded-full border border-[#D4CFC7] px-3 text-xs font-semibold text-[#070608] hover:bg-[#F5EEE7]"
                >
                  <RefreshCw className="h-3.5 w-3.5" /> New
                </button>
              </div>

              <div className="mt-3 space-y-2">
                {sessions.length > 0 && (
                  <select
                    aria-label="Saved conversation session"
                    value={activeSessionId || ""}
                    onChange={(e) => {
                      if (e.target.value) onSelectSession(e.target.value);
                    }}
                    className="h-9 w-full rounded-xl border border-[#D4CFC7] bg-white px-3 text-xs font-semibold text-[#070608] focus:border-[#070608] focus:outline-none"
                  >
                    {sessions.map((s) => (
                      <option key={s.session_id} value={s.session_id}>
                        {s.title} ({s.message_count} msg{s.message_count === 1 ? "" : "s"}
                        {s.active_case_id ? ` · ${s.active_case_id}` : ""})
                      </option>
                    ))}
                  </select>
                )}
                <select
                  aria-label="Select order reference"
                  value={selectedOrderId}
                  onChange={(e) => setSelectedOrderId(e.target.value)}
                  className="h-10 w-full rounded-xl border border-[#E5E2DC] bg-[#FAF9F7] px-3 text-xs font-medium text-[#070608] focus:border-[#070608] focus:outline-none"
                >
                  <option value="">No order selected (auto-detect or ask)</option>
                  {cust360?.orders.map((o) => (
                    <option key={o.order_id} value={o.order_id}>
                      {o.order_id} · {o.product_id} ({o.scheduled_delivery_date})
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {offlineError && (
              <div className="flex items-center gap-2 border-b border-rose-200 bg-rose-50 px-4 py-2 text-xs text-rose-800">
                <WifiOff className="h-4 w-4 shrink-0" />
                <span className="truncate">{offlineError}</span>
              </div>
            )}

            {/* Chat Messages */}
            <div className="flex-1 space-y-3.5 overflow-y-auto bg-[#FAF9F7] p-4">
              {chatHistory.length === 0 ? (
                <div className="rounded-2xl bg-white p-4 text-sm leading-relaxed text-[#4A404B] shadow-[0_2px_10px_rgba(7,6,8,0.03)]">
                  <div className="flex items-center gap-2 font-bold text-[#070608]">
                    <MessageSquare className="h-4 w-4 text-[#78AFBF]" />
                    Welcome, {cust360?.customer.display_name || "Customer"}
                  </div>
                  <p className="mt-2">
                    Tell us what happened with your milk or dairy delivery. Write in English,
                    తెలుగు, हिन्दी, or mixed-language text, and attach a photo if helpful.
                  </p>
                  <p className="mt-2.5 text-xs text-[#6A616B]">
                    ResolveIQ checks your order, prior tickets, and Sid&apos;s Farm policy live — issuing simulated wallet credit for eligible clean claims or escalating to human QA/Ops.
                  </p>
                </div>
              ) : (
                chatHistory.map((m, i) => (
                  <div key={i} className={`flex ${m.who === "user" ? "justify-end" : "justify-start"}`}>
                    <div
                      className={`max-w-[88%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                        m.who === "user"
                          ? "bg-[#070608] text-white"
                          : m.error
                          ? "border border-rose-200 bg-rose-50 text-rose-900"
                          : "bg-white text-[#070608] shadow-[0_2px_10px_rgba(7,6,8,0.04)]"
                      }`}
                    >
                      {m.image && (
                        <img
                          src={m.image}
                          alt="Uploaded complaint attachment"
                          className="mb-2.5 max-h-40 rounded-xl object-cover"
                        />
                      )}
                      {m.who === "bot" &&
                        Boolean((m.meta?.simulated_remedy as SimulatedRemedy | undefined)?.executed) && (() => {
                          const rem = m.meta?.simulated_remedy as SimulatedRemedy;
                          return (
                            <div className="mb-2.5 rounded-xl border border-[#0F3D24]/20 bg-[#D8EDE2]/75 px-3 py-2 text-xs text-[#0F3D24]">
                              <div className="flex items-center justify-between font-bold">
                                <span className="inline-flex items-center gap-1.5">
                                  <Wallet className="h-3.5 w-3.5" /> Simulated Wallet Credit
                                </span>
                                <span className="font-mono">+₹{Number(rem.amount_inr).toFixed(0)}</span>
                              </div>
                              <div className="mt-0.5 font-mono text-[10px] text-[#0F3D24]/85">
                                {rem.remedy_id} · {rem.policy_clause} · {rem.status}
                              </div>
                            </div>
                          );
                        })()}
                      <p className="whitespace-pre-wrap">{m.text}</p>
                      {m.who === "bot" && m.meta && (() => {
                        const tier =
                          m.meta.autonomy_tier ||
                          (m.meta.agent_run as Record<string, unknown> | undefined)?.autonomy_tier;
                        const steps = (m.meta.thinking_steps as ThinkingStep[] | undefined) || [];
                        const provider = m.meta.reply_provider ? String(m.meta.reply_provider) : "";
                        return (
                          <div className="mt-2.5 space-y-2 border-t border-[#EFECE6] pt-2 text-xs text-[#6A616B]">
                            <div className="flex flex-wrap items-center gap-1.5">
                              {Boolean(m.meta.case_id) && (
                                <span className="font-mono font-bold text-[#070608]">
                                  {String(m.meta.case_id)}
                                </span>
                              )}
                              {Boolean(m.meta.status) && (
                                <Badge
                                  tone={
                                    m.meta.status === "RESOLVED"
                                      ? "emerald"
                                      : m.meta.status === "ESCALATED"
                                      ? "rose"
                                      : "amber"
                                  }
                                >
                                  {String(m.meta.status)}
                                </Badge>
                              )}
                              {Boolean(tier) && (
                                <span className="rounded-full bg-[#DFF7FF] px-2 py-0.5 font-mono text-[10px] font-bold text-[#0B4F6C]">
                                  {String(tier).split("_")[0]}
                                </span>
                              )}
                              {provider && (
                                <span className="rounded-full bg-[#F5EEE7] px-2 py-0.5 text-[10px] font-semibold text-[#4A404B]">
                                  {provider.startsWith("gemini") ? "Gemini LLM" : "Policy Concierge"}
                                </span>
                              )}
                              {Boolean((m.meta.understanding as Record<string, unknown> | undefined)?.food_safety_cue) && (
                                <span className="inline-flex items-center gap-1 font-semibold text-rose-700">
                                  <ShieldAlert className="h-3.5 w-3.5" /> QA Priority
                                </span>
                              )}
                            </div>
                            {steps.length > 0 && (
                              <details className="group rounded-xl bg-[#FAF9F7] px-2.5 py-1.5 text-[11px]">
                                <summary className="flex cursor-pointer list-none items-center justify-between font-semibold text-[#4A404B]">
                                  <span>Checked {steps.length} live data sources &amp; policies</span>
                                  <ChevronDown className="h-3.5 w-3.5 transition group-open:rotate-180" />
                                </summary>
                                <div className="mt-2 space-y-1.5 border-t border-[#EFECE6] pt-1.5">
                                  {steps.map((st, idx) => (
                                    <div key={idx} className="text-[11px] leading-snug">
                                      <div className="flex items-center justify-between font-semibold text-[#070608]">
                                        <span>✓ {st.label}</span>
                                        <span className="font-mono text-[10px] text-[#6A616B]">{st.latency_ms} ms</span>
                                      </div>
                                      <div className="text-[#4A404B]">{st.detail}</div>
                                    </div>
                                  ))}
                                </div>
                              </details>
                            )}
                          </div>
                        );
                      })()}
                    </div>
                  </div>
                ))
              )}
              {busy && (
                <div className="flex justify-start">
                  <div className="w-full max-w-[92%] rounded-2xl border border-[#E5E2DC] bg-white p-3.5 text-xs shadow-[0_4px_16px_rgba(7,6,8,0.06)]">
                    <div className="flex items-center gap-2 font-bold text-[#070608]">
                      <Loader2 className="h-4 w-4 animate-spin text-[#78AFBF]" />
                      ResolveIQ Care Agent checking live records...
                    </div>
                    {thinkingSteps.length === 0 ? (
                      <div className="mt-2 text-[#6A616B]">Connecting to customer history &amp; policy engine...</div>
                    ) : (
                      <div className="mt-2.5 space-y-2">
                        {thinkingSteps.map((st) => (
                          <div key={st.step_id} className="flex items-start gap-2 leading-snug">
                            {st.status === "done" ? (
                              <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#0F3D24]" />
                            ) : (
                              <Loader2 className="mt-0.5 h-3.5 w-3.5 shrink-0 animate-spin text-[#78AFBF]" />
                            )}
                            <div className="min-w-0 flex-1">
                              <div className="flex items-center justify-between gap-2 font-semibold text-[#070608]">
                                <span>{st.label}</span>
                                {st.status === "done" && (
                                  <span className="font-mono text-[10px] text-[#6A616B]">{st.latency_ms} ms</span>
                                )}
                              </div>
                              <div className="text-[11px] text-[#4A404B]">{st.detail}</div>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>

            {imagePreview && (
              <div className="flex items-center justify-between border-t border-[#EFECE6] bg-[#F5EEE7] px-3.5 py-2">
                <div className="flex items-center gap-2.5">
                  <img src={imagePreview} alt="Preview" className="h-10 w-10 rounded-lg object-cover" />
                  <span className="text-xs font-semibold text-[#070608]">Photo ready (EXIF stripped)</span>
                </div>
                <button
                  type="button"
                  aria-label="Remove attachment"
                  onClick={() => {
                    setImagePreview(undefined);
                    if (fileRef.current) fileRef.current.value = "";
                  }}
                  className="rounded-full p-1.5 text-[#4A404B] hover:bg-white"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
            )}

            {/* Input Bar */}
            <form onSubmit={submitChat} className="border-t border-[#EFECE6] bg-white p-3">
              <div className="flex items-center gap-2">
                <input
                  ref={fileRef}
                  type="file"
                  accept="image/png,image/jpeg,image/webp"
                  onChange={handleFileChange}
                  className="hidden"
                />
                <button
                  type="button"
                  aria-label="Attach photo"
                  onClick={() => fileRef.current?.click()}
                  className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-[#D4CFC7] text-[#070608] hover:bg-[#F5EEE7]"
                >
                  <ImagePlus className="h-5 w-5" />
                </button>
                <input
                  value={chatMsg}
                  onChange={(e) => setChatMsg(e.target.value)}
                  placeholder="Describe your issue..."
                  aria-label="Complaint message"
                  className="h-11 flex-1 rounded-xl border border-[#D4CFC7] bg-[#FAF9F7] px-3.5 text-sm text-[#070608] focus:border-[#070608] focus:bg-white focus:outline-none"
                />
                <button
                  type="submit"
                  aria-label="Send message"
                  disabled={busy || !chatMsg.trim()}
                  className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-[#070608] text-[#FBD880] transition hover:bg-[#1E1A1E] disabled:opacity-40"
                >
                  <Send className="h-4 w-4" />
                </button>
              </div>
              <div className="mt-2 flex items-center justify-between px-1 text-xs text-[#6A616B]">
                <span className="inline-flex items-center gap-1">
                  <Paperclip className="h-3.5 w-3.5" /> PNG/JPG up to 5 MB
                </span>
                {latestCase && (
                  <button
                    type="button"
                    onClick={() => onRequestHandoff(latestCase.case_id)}
                    className="font-semibold text-[#070608] underline underline-offset-2"
                  >
                    Talk to human agent
                  </button>
                )}
              </div>
            </form>
          </div>
        </section>
      </div>

      {/* Signature Sid's Farm Black Trust Strip */}
      <div className="hidden bg-[#070608] py-3.5 text-center text-sm font-medium tracking-wide text-white md:block">
        Original Language Preserved &nbsp;•&nbsp; Verified Order &amp; Batch Context &nbsp;•&nbsp; Live Policy &amp; History Checks &nbsp;•&nbsp; Simulated Wallet Credits &nbsp;•&nbsp; Full Audit Trail
      </div>

      {/* 3 Signature Sid's Farm Pastel Cards Section (Desktop) */}
      <div className="mx-auto hidden max-w-7xl grid-cols-3 gap-8 px-10 py-12 md:grid">
        <div className="relative rounded-[28px] bg-[#DFF7FF] px-8 pb-8 pt-10 text-center shadow-[0_12px_32px_rgba(7,6,8,0.04)]">
          <div className="mx-auto -mt-16 mb-5 flex h-16 w-16 items-center justify-center rounded-full bg-white shadow-sm">
            <Sparkles className="h-7 w-7 text-[#070608]" />
          </div>
          <h3 className="font-sf-display text-2xl font-bold uppercase text-[#070608]">
            MULTILINGUAL INTAKE
          </h3>
          <p className="mt-2 text-sm leading-relaxed text-[#4A404B]">
            Handles Telugu, Hindi, English, Roman Telugu &amp; Hinglish without altering original customer evidence.
          </p>
        </div>

        <div className="relative rounded-[28px] bg-[#F5EEE7] px-8 pb-8 pt-10 text-center shadow-[0_12px_32px_rgba(7,6,8,0.04)]">
          <div className="mx-auto -mt-16 mb-5 flex h-16 w-16 items-center justify-center rounded-full bg-white shadow-sm">
            <FlaskConical className="h-7 w-7 text-[#070608]" />
          </div>
          <h3 className="font-sf-display text-2xl font-bold uppercase text-[#070608]">
            BATCH &amp; ORDER TRACE
          </h3>
          <p className="mt-2 text-sm leading-relaxed text-[#4A404B]">
            Links complaints strictly to verified order items, batches, routes, and riders — abstaining on guesses.
          </p>
        </div>

        <div className="relative rounded-[28px] bg-[#D8EDE2] px-8 pb-8 pt-10 text-center shadow-[0_12px_32px_rgba(7,6,8,0.04)]">
          <div className="mx-auto -mt-16 mb-5 flex h-16 w-16 items-center justify-center rounded-full bg-white shadow-sm">
            <ShieldCheck className="h-7 w-7 text-[#070608]" />
          </div>
          <h3 className="font-sf-display text-2xl font-bold uppercase text-[#070608]">
            HUMAN QA &amp; OPS CONTROL
          </h3>
          <p className="mt-2 text-sm leading-relaxed text-[#4A404B]">
            Food-safety cues escalate immediately to QA reviewers, and every incident uses exposure denominators.
          </p>
        </div>
      </div>

      {/* Editorial Visual Story Strip (Desktop) */}
      <div className="mx-auto hidden max-w-7xl grid-cols-3 items-center gap-8 border-t border-[#EFECE6] px-10 py-10 md:grid">
        <div className="text-center">
          <img src="/illustrations/farm_to_home.jpg" alt="Farm to Doorstep Traceability" className="mx-auto h-36 w-auto object-contain" />
          <div className="mt-2 text-sm font-bold text-[#070608]">Farm-to-Doorstep Link</div>
          <p className="mt-1 text-xs text-[#6A616B]">Every complaint ties to its exact delivery &amp; batch.</p>
        </div>
        <div className="text-center">
          <img src="/illustrations/support_care.jpg" alt="Customer & Agent Care" className="mx-auto h-36 w-auto object-contain" />
          <div className="mt-2 text-sm font-bold text-[#070608]">Human-Approved Care</div>
          <p className="mt-1 text-xs text-[#6A616B]">Support agents verify evidence before any reply.</p>
        </div>
        <div className="text-center">
          <img src="/illustrations/qa_scientist.jpg" alt="QA Lab & Batch Verification" className="mx-auto h-36 w-auto object-contain" />
          <div className="mt-2 text-sm font-bold text-[#070608]">QA Root-Cause Loop</div>
          <p className="mt-1 text-xs text-[#6A616B]">Clusters trigger human QA inspection, never guesswork.</p>
        </div>
      </div>

      {/* Create Demo Customer Modal */}
      <Modal open={showNewModal} title="Create Demo Customer Account" onClose={() => setShowNewModal(false)}>
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            await onCreateAccount(newForm);
            setShowNewModal(false);
          }}
          className="space-y-4"
        >
          <div>
            <label className="text-sm font-semibold text-[#070608]">Customer Name</label>
            <input
              required
              value={newForm.display_name}
              onChange={(e) => setNewForm({ ...newForm, display_name: e.target.value })}
              placeholder="e.g. Ananya Rao"
              className="mt-1.5 h-11 w-full rounded-xl border border-[#D4CFC7] px-3.5 text-sm"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-sm font-semibold text-[#070608]">City</label>
              <select
                value={newForm.city}
                onChange={(e) => setNewForm({ ...newForm, city: e.target.value })}
                className="mt-1.5 h-11 w-full rounded-xl border border-[#D4CFC7] px-3.5 text-sm"
              >
                <option value="Hyderabad">Hyderabad</option>
                <option value="Bengaluru">Bengaluru</option>
              </select>
            </div>
            <div>
              <label className="text-sm font-semibold text-[#070608]">Area</label>
              <input
                value={newForm.area}
                onChange={(e) => setNewForm({ ...newForm, area: e.target.value })}
                className="mt-1.5 h-11 w-full rounded-xl border border-[#D4CFC7] px-3.5 text-sm"
              />
            </div>
          </div>
          <button
            type="submit"
            className="h-11 w-full rounded-full bg-[#070608] text-sm font-semibold text-[#FBD880] hover:bg-[#1E1A1E]"
          >
            Create Synthetic Account
          </button>
        </form>
      </Modal>
    </div>
  );
}
