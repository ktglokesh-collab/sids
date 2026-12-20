import { Suspense, lazy, useEffect, useMemo, useRef, useState } from "react";
import { Download, KeyRound, Layers, MessageSquareText, ShieldCheck } from "lucide-react";
import {
  AgentTraceResponse,
  api,
  AutonomyStats,
  CaseDetail,
  ChatSessionMessage,
  ChatSessionSummary,
  Customer360,
  CustomerAccount,
  PolicyKbArticle,
  RoleSession,
  RuntimeMetricsResponse,
  ThinkingStep,
} from "./api";
import { SidsFarmLogo } from "./components/SidsFarmBrand";
import { Modal } from "./components/ui";

const CustomerPortal = lazy(() =>
  import("./components/CustomerPortal").then((m) => ({ default: m.CustomerPortal }))
);
const AgentConsole = lazy(() =>
  import("./components/AgentConsole").then((m) => ({ default: m.AgentConsole }))
);
const OpsCommand = lazy(() =>
  import("./components/OpsCommand").then((m) => ({ default: m.OpsCommand }))
);

type WorkspaceTab = "customer" | "agent" | "ops";

function tabFromPath(pathname: string): WorkspaceTab {
  if (pathname.startsWith("/agent")) return "agent";
  if (pathname.startsWith("/ops")) return "ops";
  return "customer";
}

export default function App() {
  const [tab, setTab] = useState<WorkspaceTab>(() => tabFromPath(window.location.pathname));
  const [geminiKey, setGeminiKey] = useState<string>(() => sessionStorage.getItem("resolveiq_gemini") || "");
  const [showKeyModal, setShowKeyModal] = useState(false);
  const [opsRole, setOpsRole] = useState<"ops_manager" | "qa_reviewer">("ops_manager");

  // Customer state (persisted across refresh)
  const [customers, setCustomers] = useState<CustomerAccount[]>([]);
  const [activeCustId, setActiveCustId] = useState<string>(
    () => localStorage.getItem("resolveiq_active_customer") || "CUST-DEMO-AREA"
  );
  const [cust360, setCust360] = useState<Customer360 | null>(null);
  const [sessions, setSessions] = useState<ChatSessionSummary[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [chatMsg, setChatMsg] = useState("");
  const [selectedOrderId, setSelectedOrderId] = useState<string>("");
  const [chatHistory, setChatHistory] = useState<
    Array<{ who: "user" | "bot"; text: string; image?: string; meta?: Record<string, unknown>; error?: boolean }>
  >([]);
  const [thinkingSteps, setThinkingSteps] = useState<ThinkingStep[]>([]);
  const [offlineError, setOfflineError] = useState<string | null>(null);

  // Agent CRM state
  const [queueItems, setQueueItems] = useState<Array<Record<string, unknown>>>([]);
  const [queueCounts, setQueueCounts] = useState<Record<string, number>>({});
  const [filters, setFilters] = useState({
    search: "",
    status: "ACTIVE",
    urgency: "ALL",
    language: "ALL",
    qa_only: false,
    sort: "urgency",
  });
  const [selectedCaseId, setSelectedCaseId] = useState<string | null>(null);
  const [caseDetail, setCaseDetail] = useState<CaseDetail | null>(null);
  const [evidenceData, setEvidenceData] = useState<{
    case_version: number;
    evidence_classes: {
      "1_customer_claims": Array<Record<string, unknown>>;
      "2_visual_observations": Array<Record<string, unknown>>;
      "3_source_system_facts": Array<Record<string, unknown>>;
      "4_human_qa_conclusions": Array<Record<string, unknown>>;
    };
    policy_checks: Array<Record<string, unknown>>;
    demo_disclosure: string;
  } | null>(null);
  const [agentCust360, setAgentCust360] = useState<Customer360 | null>(null);
  const [agentTrace, setAgentTrace] = useState<AgentTraceResponse | null>(null);
  const [draftReply, setDraftReply] = useState("");
  const [rationale, setRationale] = useState("");

  // Ops / QA state
  const [metrics, setMetrics] = useState<{
    window: string;
    kpis: Record<string, { value: number; denominator: number; definition: string }>;
    trends: Array<{ day: string; exposure: number; unique_cases: number; rate_per_1000: number }>;
  } | null>(null);
  const [incidents, setIncidents] = useState<Array<Record<string, unknown>>>([]);
  const [qaCases, setQaCases] = useState<Array<Record<string, unknown>>>([]);
  const [capas, setCapas] = useState<Array<Record<string, unknown>>>([]);
  const [policyVersions, setPolicyVersions] = useState<Array<Record<string, unknown>>>([]);
  const [policyKb, setPolicyKb] = useState<PolicyKbArticle[]>([]);
  const [autonomyStats, setAutonomyStats] = useState<AutonomyStats | null>(null);
  const [runtimeMetrics, setRuntimeMetrics] = useState<RuntimeMetricsResponse | null>(null);
  const [benchmarkReport, setBenchmarkReport] = useState<Record<string, unknown> | null>(null);

  const [toast, setToast] = useState<{ tone: "ok" | "err"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  // Sync URL routing (/customer, /agent, /ops)
  function navigate(next: WorkspaceTab) {
    setTab(next);
    const targetPath = `/${next}`;
    if (window.location.pathname !== targetPath) {
      window.history.pushState({}, "", targetPath);
    }
  }

  useEffect(() => {
    if (window.location.pathname === "/") {
      window.history.replaceState({}, "", "/customer");
    }
    const onPop = () => setTab(tabFromPath(window.location.pathname));
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  const session: RoleSession = useMemo(() => {
    if (tab === "customer") {
      return { role: "customer", actorId: activeCustId, customerId: activeCustId, geminiKey: geminiKey || undefined };
    }
    if (tab === "agent") {
      return { role: "agent", actorId: "agent-hyd-01", geminiKey: geminiKey || undefined };
    }
    return {
      role: opsRole,
      actorId: opsRole === "qa_reviewer" ? "qa-lead-01" : "ops-mgr-01",
      geminiKey: geminiKey || undefined,
    };
  }, [tab, activeCustId, opsRole, geminiKey]);

  function mapSessionMessages(msgs: ChatSessionMessage[]) {
    return msgs.map((m) => ({
      who: (m.sender === "customer" ? "user" : "bot") as "user" | "bot",
      text: m.message_text,
      image: m.attachment_url || undefined,
      meta: m.meta && Object.keys(m.meta).length > 0 ? { case_id: m.case_id, ...m.meta } : undefined,
    }));
  }

  const custReqRef = useRef(0);
  const queueReqRef = useRef(0);
  const caseReqRef = useRef(0);

  async function loadCustomers() {
    setCustomers(await api.listCustomers(session));
  }

  async function loadCustomer360(cid: string) {
    const seq = ++custReqRef.current;
    const data = await api.getCustomer360(session, cid);
    if (seq !== custReqRef.current) return;
    setCust360(data);
    setSelectedOrderId(data.orders[0]?.order_id || "");
  }

  async function hydrateCustomerSessions(cid: string, preferredSessionId?: string | null) {
    const custSess: RoleSession = {
      role: "customer",
      actorId: cid,
      customerId: cid,
      geminiKey: geminiKey || undefined,
    };
    const sessList = await api.listSessions(custSess, cid);
    setSessions(sessList);
    const saved = preferredSessionId || localStorage.getItem(`resolveiq_session_${cid}`);
    const chosen =
      (saved && sessList.some((s) => s.session_id === saved) ? saved : sessList[0]?.session_id) ||
      null;
    setActiveSessionId(chosen);
    if (chosen) {
      localStorage.setItem(`resolveiq_session_${cid}`, chosen);
      const detail = await api.getSession(custSess, chosen);
      setChatHistory(mapSessionMessages(detail.messages));
    } else {
      setChatHistory([]);
    }
  }

  async function loadAgentQueue() {
    const seq = ++queueReqRef.current;
    const [q, autoSt] = await Promise.all([
      api.getQueue(session, { ...filters, limit: 120 }),
      api.getAutonomyStats(session).catch(() => null),
    ]);
    if (seq !== queueReqRef.current) return;
    setQueueItems(q.items);
    setQueueCounts(q.counts);
    if (autoSt) setAutonomyStats(autoSt);
    if (q.items.length > 0 && (!selectedCaseId || !q.items.some((c) => c.case_id === selectedCaseId))) {
      setSelectedCaseId(String(q.items[0].case_id));
    }
  }

  async function loadCaseWorkspace(cid: string) {
    const seq = ++caseReqRef.current;
    let [d, ev, trace] = await Promise.all([
      api.getCase(session, cid),
      api.getCaseEvidence(session, cid),
      api.getAgentTrace(session, cid).catch(() => null),
    ]);
    if (seq !== caseReqRef.current) return;
    if (!d.internal_notes?.[0]?.recommendation) {
      await api.recommendCase(session, cid);
      if (seq !== caseReqRef.current) return;
      [d, ev, trace] = await Promise.all([
        api.getCase(session, cid),
        api.getCaseEvidence(session, cid),
        api.getAgentTrace(session, cid).catch(() => null),
      ]);
      if (seq !== caseReqRef.current) return;
    }
    setCaseDetail(d);
    setEvidenceData(ev);
    setAgentTrace(trace);
    const rec = d.internal_notes?.[0]?.recommendation as Record<string, unknown> | undefined;
    setDraftReply((rec?.draft_reply as string) || "");
    if (d.case.customer_id) {
      api
        .getCustomer360(session, d.case.customer_id)
        .then((c) => {
          if (seq === caseReqRef.current) setAgentCust360(c);
        })
        .catch(() => {
          if (seq === caseReqRef.current) setAgentCust360(null);
        });
    } else {
      setAgentCust360(null);
    }
  }

  async function loadOpsCommand() {
    const [m, incs, qaQ, cp, pvs, pkb, rtm, bench, autoSt] = await Promise.all([
      api.getOpsMetrics(session),
      api.listIncidentsV3(session),
      api.getQueue(session, { qa_only: true, limit: 60 }),
      api.listCapa(session),
      api.listPolicyVersions(session).catch(() => []),
      api.getPolicyKb(session).catch(() => ({ kb_articles: [], demo_only: true })),
      api.getRuntimeMetrics(session).catch(() => null),
      api.getBenchmarkRuns(session).catch(() => null),
      api.getAutonomyStats(session).catch(() => null),
    ]);
    setMetrics(m);
    setIncidents(incs);
    setQaCases(qaQ.items);
    setCapas(cp);
    setPolicyVersions(pvs);
    setPolicyKb(pkb.kb_articles || []);
    setRuntimeMetrics(rtm);
    setBenchmarkReport(bench);
    if (autoSt) setAutonomyStats(autoSt);
  }

  async function handleRunAutopilot() {
    setBusy(true);
    try {
      const res = await api.runAutopilotSweep(session, 500);
      setAutonomyStats(res.stats);
      if (tab === "agent") {
        await loadAgentQueue();
        if (selectedCaseId) await loadCaseWorkspace(selectedCaseId);
      } else if (tab === "ops") {
        await loadOpsCommand();
      }
      setToast({
        tone: "ok",
        text: `AI Autopilot swept ${res.scanned} cases: resolved ${res.autonomously_resolved}, escalated ${res.autonomously_escalated} to Ops/QA, issued ${res.simulated_credits_issued} wallet credits (₹${res.simulated_credits_total_inr}), opened ${res.auto_capas_created} CAPAs.`,
      });
    } catch (err) {
      setToast({ tone: "err", text: (err as Error).message });
    } finally {
      setBusy(false);
    }
  }

  async function handleOverrideCase() {
    if (!selectedCaseId) return;
    setBusy(true);
    try {
      const note = rationale.trim() || "Supervisor reopened AI decision for manual verification.";
      await api.overrideCase(session, selectedCaseId, note, evidenceData?.case_version);
      setRationale("");
      await loadAgentQueue();
      await loadCaseWorkspace(selectedCaseId);
      setToast({ tone: "ok", text: `Reopened ${selectedCaseId} for human agent review.` });
    } catch (err) {
      setToast({ tone: "err", text: (err as Error).message });
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    setToast(null);
    setOfflineError(null);
    if (tab === "customer") {
      localStorage.setItem("resolveiq_active_customer", activeCustId);
      loadCustomers().catch((e) => setOfflineError((e as Error).message));
      loadCustomer360(activeCustId).catch((e) => setOfflineError((e as Error).message));
      hydrateCustomerSessions(activeCustId).catch((e) => setOfflineError((e as Error).message));
    } else if (tab === "ops") {
      loadOpsCommand().catch((e) => setToast({ tone: "err", text: (e as Error).message }));
    }
  }, [tab, activeCustId, opsRole]);

  useEffect(() => {
    if (tab !== "agent") return;
    loadAgentQueue().catch((e) => setToast({ tone: "err", text: (e as Error).message }));
  }, [tab, filters]);

  useEffect(() => {
    if (tab !== "agent" || !selectedCaseId) return;
    loadCaseWorkspace(selectedCaseId).catch((e) => setToast({ tone: "err", text: (e as Error).message }));
  }, [selectedCaseId, tab]);

  async function handleSelectSession(sessionId: string) {
    setActiveSessionId(sessionId);
    localStorage.setItem(`resolveiq_session_${activeCustId}`, sessionId);
    try {
      const detail = await api.getSession(session, sessionId);
      setChatHistory(mapSessionMessages(detail.messages));
    } catch (err) {
      setToast({ tone: "err", text: (err as Error).message });
    }
  }

  async function handleNewConversation() {
    setBusy(true);
    try {
      const created = await api.createSession(session, activeCustId, "New Care Conversation");
      setSessions((prev) => [created, ...prev]);
      setActiveSessionId(created.session_id);
      localStorage.setItem(`resolveiq_session_${activeCustId}`, created.session_id);
      setChatHistory([]);
    } catch (err) {
      setToast({ tone: "err", text: (err as Error).message });
    } finally {
      setBusy(false);
    }
  }

  async function handleStartScenario(targetCustomerId: string, presetMessage: string) {
    setBusy(true);
    try {
      let chosenCustId = targetCustomerId;
      let orderRefText = "ORD-DEMO-CLEAN-2";
      if (targetCustomerId === "CUST-DEMO-CLEAN") {
        const cleanCheck = await api.getCustomer360(
          { role: "customer", actorId: "CUST-DEMO-CLEAN", customerId: "CUST-DEMO-CLEAN" },
          "CUST-DEMO-CLEAN"
        );
        if (cleanCheck.prior_cases.length > 0 || (cleanCheck.wallet_credits?.length || 0) > 0) {
          const fresh = await api.createCustomer(session, {
            display_name: `Meera Demo (${new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })})`,
            city: "Bengaluru",
            area: "Koramangala",
            preferred_language: "en",
            product_id: "MILK_A2_1L",
            quantity: 2,
            delivery_status: "NOT_DELIVERED",
          });
          chosenCustId = String(fresh.customer_id);
          orderRefText = String(fresh.initial_order_id);
          await loadCustomers();
        }
      }
      const targetSess: RoleSession = {
        role: "customer",
        actorId: chosenCustId,
        customerId: chosenCustId,
        geminiKey: geminiKey || undefined,
      };
      const created = await api.createSession(targetSess, chosenCustId, "Demo Refund Conversation");
      localStorage.setItem(`resolveiq_session_${chosenCustId}`, created.session_id);
      localStorage.setItem("resolveiq_active_customer", chosenCustId);
      setChatHistory([]);
      setActiveSessionId(created.session_id);
      setActiveCustId(chosenCustId);
      setSelectedOrderId(orderRefText);
      setChatMsg(presetMessage.replace("ORD-DEMO-CLEAN-2", orderRefText));
    } catch (err) {
      setToast({ tone: "err", text: (err as Error).message });
    } finally {
      setBusy(false);
    }
  }

  async function handleSendChat(e: React.FormEvent, imageBase64?: string) {
    e.preventDefault();
    if (!chatMsg.trim()) return;
    setBusy(true);
    setOfflineError(null);
    setThinkingSteps([]);
    const userText = chatMsg;
    setChatHistory((prev) => [...prev, { who: "user", text: userText, image: imageBase64 }]);
    try {
      const res = await api.customerChatStream(
        session,
        {
          customer_id: activeCustId,
          message: userText,
          session_id: activeSessionId || undefined,
          order_id: selectedOrderId || undefined,
          has_attachment: Boolean(imageBase64),
          image_base64: imageBase64,
          pace_ms: 220,
        },
        (step) => {
          setThinkingSteps((prev) => {
            const idx = prev.findIndex((s) => s.step_id === step.step_id);
            if (idx === -1) return [...prev, step];
            const next = [...prev];
            next[idx] = step;
            return next;
          });
        }
      );
      const resolvedSessId = res.session_id ? String(res.session_id) : activeSessionId;
      if (resolvedSessId) {
        setActiveSessionId(resolvedSessId);
        localStorage.setItem(`resolveiq_session_${activeCustId}`, resolvedSessId);
      }
      setChatHistory((prev) => [...prev, { who: "bot", text: String(res.bot_reply), meta: res }]);
      setChatMsg("");
      await Promise.all([
        loadCustomer360(activeCustId),
        loadCustomers(),
        api.listSessions(session, activeCustId).then(setSessions),
      ]);
    } catch (err) {
      const msg = (err as Error).message;
      setOfflineError(msg);
      setChatHistory((prev) => [...prev, { who: "bot", text: `Could not send: ${msg}`, error: true }]);
    } finally {
      setThinkingSteps([]);
      setBusy(false);
    }
  }

  async function handleCreateAccount(form: {
    display_name: string;
    city: string;
    area: string;
    preferred_language: string;
    product_id: string;
    quantity: number;
  }) {
    setBusy(true);
    try {
      const created = await api.createCustomer(session, form);
      const newId = String(created.customer_id);
      await loadCustomers();
      setActiveCustId(newId);
      setChatHistory([]);
      setToast({ tone: "ok", text: `Created synthetic account ${newId}` });
    } catch (err) {
      setToast({ tone: "err", text: (err as Error).message });
    } finally {
      setBusy(false);
    }
  }

  async function handleRequestHandoff(caseId: string) {
    await api.requestHandoff(session, caseId, "Customer requested human agent from Care UI.");
    setToast({ tone: "ok", text: `Human handoff requested for ${caseId}` });
    await loadCustomer360(activeCustId);
  }

  async function handleRecommend() {
    if (!selectedCaseId) return;
    setBusy(true);
    try {
      await api.recommendCase(session, selectedCaseId);
      await loadCaseWorkspace(selectedCaseId);
      setToast({ tone: "ok", text: "Case re-evaluated against deterministic demo policy." });
    } catch (err) {
      setToast({ tone: "err", text: (err as Error).message });
    } finally {
      setBusy(false);
    }
  }

  async function handleDecideV3(action: string) {
    if (!selectedCaseId) return;
    setBusy(true);
    try {
      const idem = `dec-${selectedCaseId}-${evidenceData?.case_version ?? 1}-${action}`;
      const res = await api.decideCaseV3(
        session,
        selectedCaseId,
        {
          action,
          expected_case_version: evidenceData?.case_version ?? 1,
          rationale: rationale || `Agent ${action} via ResolveIQ Workspace`,
          edited_reply_text: draftReply || undefined,
          send_reply: true,
        },
        idem
      );
      setRationale("");
      await loadAgentQueue();
      await loadCaseWorkspace(selectedCaseId);
      const out = res.outbound_result as Record<string, unknown> | undefined;
      setToast({
        tone: "ok",
        text: `Case ${res.new_status}${out ? ` · Outbound: ${out.status}` : ""}`,
      });
    } catch (err) {
      setToast({ tone: "err", text: (err as Error).message });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-white text-[#070608]">
      {/* Top Bar — Generous 80px Sid's Farm Header */}
      <header className="flex h-20 shrink-0 items-center justify-between border-b border-[#EFECE6] bg-white px-5 shadow-[0_2px_12px_rgba(7,6,8,0.04)] md:px-10">
        <div className="flex items-center gap-4">
          <SidsFarmLogo />
          <span className="hidden rounded-full bg-[#DFF7FF] px-3 py-1 text-xs font-semibold text-[#0B4F6C] xl:inline">
            Concept Demo · Synthetic Data
          </span>
        </div>

        {/* Route Switcher (/customer, /agent, /ops) */}
        <nav aria-label="Primary workspaces" className="flex items-center gap-5 md:gap-9">
          {(
            [
              ["customer", "Customer Care", MessageSquareText],
              ["agent", "Agent Workspace", Layers],
              ["ops", "Ops & QA", ShieldCheck],
            ] as const
          ).map(([id, label, Icon]) => {
            const active = tab === id;
            return (
              <button
                key={id}
                type="button"
                onClick={() => navigate(id)}
                className={`relative inline-flex items-center gap-2 py-2.5 text-[15px] transition ${
                  active ? "font-bold text-[#070608]" : "font-medium text-[#4A404B] hover:text-[#070608]"
                }`}
              >
                <Icon className={`h-4 w-4 ${active ? "text-[#78AFBF]" : ""}`} />
                <span className="hidden sm:inline">{label}</span>
                {active && (
                  <span className="absolute inset-x-0 -bottom-[2px] h-[3px] rounded-full bg-[#FBD880]" />
                )}
              </button>
            );
          })}
        </nav>

        <div className="flex items-center gap-2.5">
          <a
            href="/api/v1/demo-video"
            download="ResolveIQ_SidsFarm_Demo.mp4"
            className="inline-flex items-center gap-1.5 rounded-full border border-[#D4CFC7] bg-white px-3.5 py-2 text-sm font-medium text-[#070608] transition hover:border-[#070608] hover:bg-[#FBD880]/25"
          >
            <Download className="h-4 w-4" />
            <span className="hidden lg:inline">Export Video</span>
          </a>
          <button
            type="button"
            onClick={() => setShowKeyModal(true)}
            className={`inline-flex items-center gap-2 rounded-full border px-4 py-2 text-sm font-medium transition ${
              geminiKey
                ? "border-[#D8EDE2] bg-[#D8EDE2] text-[#0F3D24]"
                : "border-[#070608]/25 bg-white text-[#070608] hover:border-[#070608]"
            }`}
          >
            <KeyRound className="h-4 w-4" />
            <span className="hidden md:inline">{geminiKey ? "Gemini Connected" : "AI Key"}</span>
          </button>
        </div>
      </header>

      {/* Toast */}
      {toast && (
        <div
          className={`flex items-center justify-between border-b px-6 py-2 text-xs font-medium ${
            toast.tone === "ok"
              ? "border-emerald-200 bg-emerald-50 text-emerald-900"
              : "border-rose-200 bg-rose-50 text-rose-900"
          }`}
        >
          <span>{toast.text}</span>
          <button type="button" onClick={() => setToast(null)} className="text-[11px] underline">
            Dismiss
          </button>
        </div>
      )}

      {/* Active Route (Code-split per workspace) */}
      <Suspense
        fallback={
          <div className="flex flex-1 items-center justify-center bg-[#FAF9F7] text-sm font-medium text-[#4A404B]">
            Loading workspace...
          </div>
        }
      >
        {tab === "customer" && (
          <CustomerPortal
            customers={customers}
            activeCustId={activeCustId}
            onSelectCustomer={(id) => {
              setActiveCustId(id);
              localStorage.setItem("resolveiq_active_customer", id);
            }}
            cust360={cust360}
            sessions={sessions}
            activeSessionId={activeSessionId}
            onSelectSession={handleSelectSession}
            chatHistory={chatHistory}
            thinkingSteps={thinkingSteps}
            chatMsg={chatMsg}
            setChatMsg={setChatMsg}
            selectedOrderId={selectedOrderId}
            setSelectedOrderId={setSelectedOrderId}
            onSendChat={handleSendChat}
            onNewConversation={handleNewConversation}
            onStartScenario={handleStartScenario}
            onRequestHandoff={handleRequestHandoff}
            onCreateAccount={handleCreateAccount}
            busy={busy}
            offlineError={offlineError}
          />
        )}

        {tab === "agent" && (
          <AgentConsole
            queueItems={queueItems}
            queueCounts={queueCounts}
            filters={filters}
            setFilters={setFilters}
            selectedCaseId={selectedCaseId}
            onSelectCase={setSelectedCaseId}
            caseDetail={caseDetail}
            evidenceData={evidenceData}
            agentCust360={agentCust360}
            agentTrace={agentTrace}
            autonomyStats={autonomyStats}
            draftReply={draftReply}
            setDraftReply={setDraftReply}
            rationale={rationale}
            setRationale={setRationale}
            onRecommend={handleRecommend}
            onDecideV3={handleDecideV3}
            onRunAutopilot={handleRunAutopilot}
            onOverrideCase={handleOverrideCase}
            busy={busy}
          />
        )}

        {tab === "ops" && (
          <OpsCommand
            opsRole={opsRole}
            setOpsRole={setOpsRole}
            metrics={metrics}
            incidents={incidents}
            qaCases={qaCases}
            capas={capas}
            policyVersions={policyVersions}
            policyKb={policyKb}
            autonomyStats={autonomyStats}
            onRunAutopilot={handleRunAutopilot}
            runtimeMetrics={runtimeMetrics}
            benchmarkReport={benchmarkReport}
            onAssignIncident={async (incId, ownerId) => {
              await api.assignIncident(session, incId, ownerId, opsRole);
              await loadOpsCommand();
              setToast({ tone: "ok", text: `Assigned ${incId} to ${ownerId}` });
            }}
            onAddIncidentNote={async (incId, hyp, note) => {
              await api.addIncidentNote(session, incId, hyp || undefined, note);
              await loadOpsCommand();
              setToast({ tone: "ok", text: `Saved investigation note on ${incId}` });
            }}
            onRecordDisposition={async (incId, disp, note) => {
              await api.recordIncidentDisposition(session, incId, disp, note);
              await loadOpsCommand();
              setToast({ tone: "ok", text: `Recorded human disposition ${disp} on ${incId}` });
            }}
            onRecordQaConclusion={async (cid, payload) => {
              await api.recordQaConclusion(session, cid, payload);
              await loadOpsCommand();
              setToast({ tone: "ok", text: `Human QA conclusion recorded for ${cid}` });
            }}
            onOpenCapa={async (s) => {
              await api.openCapa(session, {
                entity_type: String(s.entity_type),
                entity_id: String(s.entity_id),
                containment_action: `Hold/inspect ${String(s.entity_type)} ${String(s.entity_id)}`,
                corrective_action: "Verify cold-chain & seal integrity before next dispatch.",
              });
              await loadOpsCommand();
              setToast({ tone: "ok", text: `Opened CAPA for ${String(s.entity_id)}` });
            }}
            onCloseCapa={async (capaId) => {
              await api.updateCapa(session, capaId, {
                status: "VERIFIED_CLOSED",
                effectiveness_notes: "QA verified effectiveness on follow-up sample.",
              });
              await loadOpsCommand();
              setToast({ tone: "ok", text: `Verified & closed CAPA #${capaId}` });
            }}
          />
        )}
      </Suspense>

      <Modal open={showKeyModal} title="Optional Gemini API Key (Live LLM Mode)" onClose={() => setShowKeyModal(false)}>
        <div className="space-y-3 text-xs text-slate-600">
          <p>
            ResolveIQ runs 100% locally in deterministic demo mode without any API key. If you have
            a Gemini API key, paste it here (stored in sessionStorage only).
          </p>
          <input
            type="password"
            value={geminiKey}
            onChange={(e) => setGeminiKey(e.target.value)}
            placeholder="AIza..."
            className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
          />
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => {
                sessionStorage.removeItem("resolveiq_gemini");
                setGeminiKey("");
                setShowKeyModal(false);
              }}
              className="rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-medium"
            >
              Clear
            </button>
            <button
              type="button"
              onClick={() => {
                if (geminiKey) sessionStorage.setItem("resolveiq_gemini", geminiKey);
                setShowKeyModal(false);
              }}
              className="rounded-xl bg-teal-700 px-4 py-1.5 text-xs font-semibold text-white"
            >
              Save
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
