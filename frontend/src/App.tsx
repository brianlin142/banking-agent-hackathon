import { useCallback, useEffect, useRef, useState } from "react";
import { api, streamEvents } from "./api";
import { ChatPanel } from "./components/ChatPanel";
import { CitationDrawer } from "./components/CitationDrawer";
import { CompliancePanel } from "./components/CompliancePanel";
import { CustomerBar } from "./components/CustomerBar";
import { KnowledgePanel } from "./components/KnowledgePanel";
import { ProposalPanel } from "./components/ProposalPanel";
import { ReviewPanel } from "./components/ReviewPanel";
import { StepsPanel, type Turn } from "./components/StepsPanel";
import { WealthClientList } from "./components/WealthClientList";
import type {
  AgentEvent,
  ChatItem,
  Citation,
  CustomerDetail,
  CustomerSummary,
  Health,
  PendingCard,
  Proposal,
  WealthClient,
  Workflow,
} from "./types";

const DEFAULT_CUSTOMER = "P001";
const DEFAULT_CLIENT = "W001";
type WorkflowId = "retail_demo" | "wealth_proposal";
type SideTab = "steps" | "proposal" | "compliance";

export default function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  const [workflowId, setWorkflowId] = useState<WorkflowId>("wealth_proposal");
  const [customers, setCustomers] = useState<CustomerSummary[]>([]);
  const [wealthClients, setWealthClients] = useState<WealthClient[]>([]);
  const [customerId, setCustomerId] = useState(DEFAULT_CLIENT);
  const [detail, setDetail] = useState<CustomerDetail | null>(null);
  const [sessionId, setSessionId] = useState("");
  const [items, setItems] = useState<ChatItem[]>([]);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [pending, setPending] = useState<PendingCard[]>([]);
  const [busy, setBusy] = useState(false);
  const [citation, setCitation] = useState<Citation | null>(null);
  const [tab, setTab] = useState<"chat" | "kb">("chat");
  const [kbDoc, setKbDoc] = useState({ docId: "KB-POL-01", highlight: "" });
  const [proposal, setProposal] = useState<Proposal | null>(null);
  const [sideTab, setSideTab] = useState<SideTab>("steps");
  const [notice, setNotice] = useState("");
  const [role, setRole] = useState<"advisor" | "supervisor">("advisor");
  const nextId = useRef(1);
  const wealth = workflowId === "wealth_proposal";

  const refreshDetail = useCallback(
    (id: string, wf: WorkflowId) => (wf === "retail_demo" ? api.customer(id).then(setDetail).catch(() => setDetail(null)) : setDetail(null)),
    [],
  );

  const startSession = useCallback(
    async (id: string, wf: WorkflowId) => {
      const { session_id } = await api.createSession(id, wf);
      setSessionId(session_id);
      setItems([]);
      setTurns([]);
      setPending([]);
      setCitation(null);
      setProposal(null);
      setNotice("");
      setSideTab("steps");
      refreshDetail(id, wf);
    },
    [refreshDetail],
  );

  useEffect(() => {
    api.health().then(setHealth).catch(() => setHealth(null));
    api.workflows().then(setWorkflows).catch(() => setWorkflows([]));
    api.customers().then(setCustomers);
    api.wealthClients().then(setWealthClients).catch(() => setWealthClients([]));
    startSession(DEFAULT_CLIENT, "wealth_proposal").catch(() => {
      setWorkflowId("retail_demo");
      setCustomerId(DEFAULT_CUSTOMER);
      startSession(DEFAULT_CUSTOMER, "retail_demo");
    });
  }, [startSession]);

  const push = (role: ChatItem["role"], text: string, citations?: Citation[]) =>
    setItems((prev) => [...prev, { id: nextId.current++, role, text, citations }]);

  const handleEvent = (turnId: number) => (e: AgentEvent) => {
    if (e.type === "proposal_updated") {
      setProposal(e.proposal);
      return;
    }
    setTurns((prev) => prev.map((t) => (t.id === turnId ? { ...t, events: [...t.events, e] } : t)));
    if (e.type === "message") push("assistant", e.text, e.citations);
    if (e.type === "error") push("error", e.message);
    if (e.type === "confirmation_required")
      setPending((prev) => [...prev, { action_id: e.action_id, title: e.card.title, fields: e.card.fields }]);
  };

  const run = async (turnId: number, url: string, body: unknown) => {
    setBusy(true);
    try {
      await streamEvents(url, body, handleEvent(turnId));
    } catch (err) {
      push("error", `連線錯誤：${(err as Error).message}`);
    } finally {
      setBusy(false);
      refreshDetail(customerId, workflowId);
    }
  };

  const send = (text: string) => {
    push("user", text);
    setPending([]);
    const turnId = nextId.current++;
    setTurns((prev) => [...prev, { id: turnId, question: text, events: [] }]);
    run(turnId, "/api/chat", { session_id: sessionId, message: text });
  };

  const decide = (actionId: string, approve: boolean) => {
    setPending((prev) => prev.filter((p) => p.action_id !== actionId));
    push("user", approve ? "（按下確認）" : "（按下取消）");
    const turnId = turns.length ? turns[turns.length - 1].id : nextId.current++;
    run(turnId, `/api/actions/${actionId}`, { session_id: sessionId, approve });
  };

  const switchCustomer = (id: string) => {
    setCustomerId(id);
    startSession(id, workflowId);
  };

  const switchWorkflow = (wf: string) => {
    const next = wf as WorkflowId;
    const id = next === "wealth_proposal" ? DEFAULT_CLIENT : DEFAULT_CUSTOMER;
    setWorkflowId(next);
    setRole("advisor");
    setCustomerId(id);
    startSession(id, next);
  };

  const switchRole = (r: "advisor" | "supervisor") => {
    setRole(r);
    setCitation(null);
    // 切回理專時重抓建議書（主管可能剛核准或退回）
    if (r === "advisor" && proposal) api.proposal(proposal.proposal_id).then(setProposal).catch(() => undefined);
  };

  const reset = async () => {
    await api.reset();
    await startSession(customerId, workflowId);
  };

  const openDoc = (docId: string, highlight = "") => {
    setKbDoc({ docId, highlight });
    setTab("kb");
  };

  const isBusiness = customers.find((c) => c.customer_id === customerId)?.type === "business";
  const wf = workflows.find((w) => w.workflow_id === workflowId);
  const client = wealthClients.find((c) => c.customer_id === customerId);
  const latest = proposal?.compliance_history[proposal.compliance_history.length - 1];

  return (
    <div className="app">
      <CustomerBar
        customers={customers}
        customerId={customerId}
        detail={detail}
        health={health}
        busy={busy}
        onSwitch={switchCustomer}
        onReset={reset}
        workflows={workflows}
        workflowId={workflowId}
        onWorkflow={switchWorkflow}
        role={role}
        onRole={switchRole}
      />
      <nav className="tabs">
        <button className={tab === "chat" ? "active" : ""} onClick={() => setTab("chat")}>
          {wealth ? "工作台" : "對話"}
        </button>
        <button className={tab === "kb" ? "active" : ""} onClick={() => setTab("kb")}>
          知識庫
        </button>
        {wealth && role === "advisor" && client && (
          <span className="tab-context">
            目前客戶：<b>{client.name}</b>・{client.age} 歲・{client.risk_profile}型
          </span>
        )}
      </nav>
      {tab === "kb" && (
        <KnowledgePanel docId={kbDoc.docId} highlight={kbDoc.highlight} onSelect={(docId) => setKbDoc({ docId, highlight: "" })} />
      )}
      {tab === "chat" && wealth && role === "supervisor" && (
        <div className="layout review-wrap">
          <ReviewPanel onOpenCitation={setCitation} onOpenDoc={(d) => openDoc(d)}
            onDecided={(p) => { if (proposal?.proposal_id === p.proposal_id) setProposal(p); }} />
          {citation && (
            <CitationDrawer citation={citation} onClose={() => setCitation(null)} onOpenDoc={(docId, h) => openDoc(docId, h)} />
          )}
        </div>
      )}
      <div className={`layout${wealth ? " layout-wealth" : ""}`} hidden={tab !== "chat" || (wealth && role === "supervisor")}>
        {wealth && <WealthClientList clients={wealthClients} selected={customerId} busy={busy} onSelect={switchCustomer} />}
        <ChatPanel
          items={items}
          pending={pending}
          busy={busy}
          isBusiness={isBusiness}
          onSend={send}
          onDecide={decide}
          onOpenCitation={setCitation}
          samples={wealth ? [...(wf?.samples ?? []), "送出覆核"] : undefined}
          placeholder={wealth ? "例如：幫我準備這位客戶下週面談的建議書" : undefined}
        />
        <div className="side">
          {wealth && (
            <nav className="side-tabs">
              <button className={sideTab === "steps" ? "active" : ""} onClick={() => setSideTab("steps")}>
                步驟
              </button>
              <button className={sideTab === "proposal" ? "active" : ""} onClick={() => setSideTab("proposal")}>
                建議書{proposal ? `（${proposal.status_label}）` : ""}
              </button>
              <button className={sideTab === "compliance" ? "active" : ""} onClick={() => setSideTab("compliance")}>
                合規檢查
                {latest && (
                  <span className={`dot ${latest.block_count ? "dot-block" : latest.warn_count ? "dot-warn" : "dot-ok"}`} />
                )}
              </button>
            </nav>
          )}
          {notice && wealth && <div className="notice" onClick={() => setNotice("")}>{notice}</div>}
          {(!wealth || sideTab === "steps") && <StepsPanel turns={turns} />}
          {wealth && sideTab === "proposal" && (
            <div className="side-scroll">
              <ProposalPanel proposal={proposal} onOpenCitation={setCitation}
                onChanged={(p, msg) => { setProposal(p); setNotice(msg); }} />
            </div>
          )}
          {wealth && sideTab === "compliance" && (
            <div className="side-scroll">
              <CompliancePanel proposal={proposal} onOpenDoc={(d) => openDoc(d)} />
            </div>
          )}
          {citation && (
            <CitationDrawer citation={citation} onClose={() => setCitation(null)} onOpenDoc={(docId, h) => openDoc(docId, h)} />
          )}
        </div>
      </div>
    </div>
  );
}
