import { useCallback, useEffect, useRef, useState } from "react";
import { api, streamEvents } from "./api";
import { ChatPanel } from "./components/ChatPanel";
import { CitationDrawer } from "./components/CitationDrawer";
import { CloudStatusBar } from "./components/CloudStatusBar";
import { CompliancePanel } from "./components/CompliancePanel";
import { CreditCaseList } from "./components/CreditCaseList";
import { CreditDeptPanel } from "./components/CreditDeptPanel";
import { CustomerBar } from "./components/CustomerBar";
import { KnowledgePanel } from "./components/KnowledgePanel";
import { MeetingPanel } from "./components/MeetingPanel";
import { ProposalPanel } from "./components/ProposalPanel";
import { ReviewPanel } from "./components/ReviewPanel";
import { ReviewQuestionsPanel } from "./components/ReviewQuestionsPanel";
import { StepsPanel, type Turn } from "./components/StepsPanel";
import { WealthClientList } from "./components/WealthClientList";
import type {
  AgentEvent,
  ChatItem,
  Citation,
  CloudStatus,
  CreditCase,
  CustomerDetail,
  CustomerSummary,
  Health,
  MeetingState,
  PendingCard,
  EditableRow,
  Proposal,
  WealthClient,
  Workflow,
} from "./types";

const DEFAULT_CUSTOMER = "P001";
const DEFAULT_CLIENT = "W001";
const DEFAULT_CASE = "CR-001";
type WorkflowId = "retail_demo" | "wealth_proposal" | "credit_memo";
type SideTab = "steps" | "proposal" | "compliance" | "meeting" | "review";

export default function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  const [workflowId, setWorkflowId] = useState<WorkflowId>("wealth_proposal");
  const [customers, setCustomers] = useState<CustomerSummary[]>([]);
  const [wealthClients, setWealthClients] = useState<WealthClient[]>([]);
  const [creditCases, setCreditCases] = useState<CreditCase[]>([]);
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
  const [cloud, setCloud] = useState<CloudStatus | null>(null);
  const [meeting, setMeeting] = useState<MeetingState>({});
  const nextId = useRef(1);
  const wealth = workflowId === "wealth_proposal";
  const credit = workflowId === "credit_memo";
  const ws = wealth || credit; // 行員工作台版面（流程 A、B 共用）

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
      setMeeting({});
      setNotice("");
      setSideTab("steps");
      refreshDetail(id, wf);
    },
    [refreshDetail],
  );

  useEffect(() => {
    api.health().then(setHealth).catch(() => setHealth(null));
    api.workflows().then(setWorkflows).catch(() => setWorkflows([]));
    api.cloudStatus().then(setCloud).catch(() => setCloud(null));
    api.customers().then(setCustomers);
    api.wealthClients().then(setWealthClients).catch(() => setWealthClients([]));
    api.creditCases().then(setCreditCases).catch(() => setCreditCases([]));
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
    if (e.type === "tool_result" && e.ok && e.tool === "transcribe_meeting")
      setMeeting((m) => ({ ...m, transcript: e.result as MeetingState["transcript"] }));
    if (e.type === "tool_result" && e.ok && e.tool === "summarize_meeting") {
      setMeeting((m) => ({ ...m, summary: e.result as MeetingState["summary"] }));
      setSideTab("meeting");
    }
    if (e.type === "review_questions") setSideTab("review");
    if (e.type === "message") push("assistant", e.text, e.citations);
    if (e.type === "error") push("error", e.message);
    if (e.type === "confirmation_required")
      setPending((prev) => [...prev, { action_id: e.action_id, ...e.card }]);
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
      api.cloudStatus().then(setCloud).catch(() => undefined);
      api.creditCases().then(setCreditCases).catch(() => undefined);
    }
  };

  const send = (text: string) => {
    push("user", text);
    setPending([]);
    const turnId = nextId.current++;
    setTurns((prev) => [...prev, { id: turnId, question: text, events: [] }]);
    run(turnId, "/api/chat", { session_id: sessionId, message: text });
  };

  const decide = (actionId: string, approve: boolean, edits?: { rows: EditableRow[] }) => {
    setPending((prev) => prev.filter((p) => p.action_id !== actionId));
    push("user", approve ? "（按下確認）" : "（按下取消）");
    const turnId = turns.length ? turns[turns.length - 1].id : nextId.current++;
    run(turnId, `/api/actions/${actionId}`, { session_id: sessionId, approve, ...(approve && edits ? { edits } : {}) });
  };

  // 上傳（F-31／F-32）：音檔 → 請 Agent 轉逐字稿並整理；圖片／PDF → 請 Agent 判讀（F-31）
  const upload = async (file: File) => {
    try {
      const info = await api.upload(file, sessionId);
      if (info.kind === "audio") {
        setMeeting({ upload: info });
        send(`幫我整理這段面談錄音（檔案 ${info.file_id}）`);
      } else {
        send(`幫我判讀這份文件（檔案 ${info.file_id}，${info.filename}）`);
      }
    } catch (err) {
      push("error", `上傳失敗：${(err as Error).message}`);
    }
  };

  const switchCustomer = (id: string) => {
    setCustomerId(id);
    startSession(id, workflowId);
  };

  const switchWorkflow = (wf: string) => {
    const next = wf as WorkflowId;
    const id = next === "wealth_proposal" ? DEFAULT_CLIENT : next === "credit_memo" ? DEFAULT_CASE : DEFAULT_CUSTOMER;
    setWorkflowId(next);
    setRole("advisor");
    setCustomerId(id);
    startSession(id, next);
  };

  const switchRole = (r: "advisor" | "supervisor") => {
    setRole(r);
    setCitation(null);
    // 切回理專時重抓建議書（主管可能剛核准或退回）
    if (r === "advisor" && proposal)
      (proposal.kind === "credit" ? api.creditReport : api.proposal)(proposal.proposal_id).then(setProposal).catch(() => undefined);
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
  const creditCase = creditCases.find((c) => c.case_id === customerId);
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
      {ws && (
        <CloudStatusBar status={cloud} health={health} busy={busy}
          onRefresh={() => api.cloudRefresh().then(setCloud).catch(() => undefined)} />
      )}
      <nav className="tabs">
        <button className={tab === "chat" ? "active" : ""} onClick={() => setTab("chat")}>
          {ws ? "工作台" : "對話"}
        </button>
        <button className={tab === "kb" ? "active" : ""} onClick={() => setTab("kb")}>
          知識庫
        </button>
        {credit && role === "advisor" && creditCase && (
          <span className="tab-context">
            目前案件：<b>{creditCase.case_id} {creditCase.borrower_name}</b>・{creditCase.purpose_text}・{creditCase.status_label}
          </span>
        )}
        {wealth && role === "advisor" && client && (
          <span className="tab-context">
            目前客戶：<b>{client.name}</b>・{client.age} 歲・{client.risk_profile}型
          </span>
        )}
      </nav>
      {tab === "kb" && (
        <KnowledgePanel docId={kbDoc.docId} highlight={kbDoc.highlight} onSelect={(docId) => setKbDoc({ docId, highlight: "" })} />
      )}
      {tab === "chat" && credit && role === "supervisor" && (
        <div className="layout review-wrap">
          <CreditDeptPanel onOpenCitation={setCitation}
            onDecided={(p) => { if (proposal?.proposal_id === p.proposal_id) setProposal(p); }} />
          {citation && (
            <CitationDrawer citation={citation} onClose={() => setCitation(null)} onOpenDoc={(docId, h) => openDoc(docId, h)} />
          )}
        </div>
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
      <div className={`layout${ws ? " layout-wealth" : ""}`} hidden={tab !== "chat" || (ws && role === "supervisor")}>
        {credit && <CreditCaseList cases={creditCases} selected={customerId} busy={busy} onSelect={switchCustomer} />}
        {wealth && <WealthClientList clients={wealthClients} selected={customerId} busy={busy} onSelect={switchCustomer} />}
        <ChatPanel
          items={items}
          pending={pending}
          busy={busy}
          isBusiness={isBusiness}
          onSend={send}
          onDecide={decide}
          onOpenCitation={setCitation}
          samples={wealth ? [...(wf?.samples ?? []), "送出覆核"] : credit ? wf?.samples : undefined}
          placeholder={wealth ? "例如：幫我準備這位客戶下週面談的建議書" : credit ? "例如：幫我做這件的授信報告" : undefined}
          onUpload={wealth ? upload : undefined}
        />
        <div className="side">
          {ws && (
            <nav className="side-tabs">
              <button className={sideTab === "steps" ? "active" : ""} onClick={() => setSideTab("steps")}>
                步驟
              </button>
              <button className={sideTab === "proposal" ? "active" : ""} onClick={() => setSideTab("proposal")}>
                {credit ? "報告" : "建議書"}{proposal ? `（${proposal.status_label}）` : ""}
              </button>
              {credit ? (
                <button className={sideTab === "review" ? "active" : ""} onClick={() => setSideTab("review")}>
                  審查員提問
                  {proposal?.review_questions?.some((q) => q.severity === "high" && !q.answer) ? <span className="dot dot-block" /> : null}
                </button>
              ) : (
                <button className={sideTab === "meeting" ? "active" : ""} onClick={() => setSideTab("meeting")}>
                  面談紀錄
                  {meeting.summary?.kyc_gaps.length ? <span className="dot dot-warn" /> : null}
                </button>
              )}
              <button className={sideTab === "compliance" ? "active" : ""} onClick={() => setSideTab("compliance")}>
                合規檢查
                {latest && (
                  <span className={`dot ${latest.block_count ? "dot-block" : latest.warn_count ? "dot-warn" : "dot-ok"}`} />
                )}
              </button>
            </nav>
          )}
          {notice && ws && <div className="notice" onClick={() => setNotice("")}>{notice}</div>}
          {(!ws || sideTab === "steps") && (
            <StepsPanel turns={turns} demo={{ llm: health?.llm_provider ?? "mock", cloud: cloud?.mode ?? "mock" }} />
          )}
          {ws && sideTab === "proposal" && (
            <div className="side-scroll">
              <ProposalPanel proposal={proposal} onOpenCitation={setCitation}
                emptyText={credit ? "還沒有授信報告。選一個案件，請 Agent「幫我做這件的授信報告」。" : undefined}
                onChanged={(p, msg) => { setProposal(p); setNotice(msg); }} />
            </div>
          )}
          {wealth && sideTab === "meeting" && (
            <div className="side-scroll">
              <MeetingPanel meeting={meeting} />
            </div>
          )}
          {credit && sideTab === "review" && (
            <div className="side-scroll">
              <ReviewQuestionsPanel proposal={proposal} onChanged={(p, msg) => { setProposal(p); setNotice(msg); }} />
            </div>
          )}
          {ws && sideTab === "compliance" && (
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
