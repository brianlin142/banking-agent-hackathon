import { useCallback, useEffect, useRef, useState } from "react";
import { api, streamEvents } from "./api";
import { ChatPanel } from "./components/ChatPanel";
import { CitationDrawer } from "./components/CitationDrawer";
import { CustomerBar } from "./components/CustomerBar";
import { StepsPanel, type Turn } from "./components/StepsPanel";
import type { AgentEvent, ChatItem, Citation, CustomerDetail, CustomerSummary, Health, PendingCard } from "./types";

const DEFAULT_CUSTOMER = "P001";

export default function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [customers, setCustomers] = useState<CustomerSummary[]>([]);
  const [customerId, setCustomerId] = useState(DEFAULT_CUSTOMER);
  const [detail, setDetail] = useState<CustomerDetail | null>(null);
  const [sessionId, setSessionId] = useState("");
  const [items, setItems] = useState<ChatItem[]>([]);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [pending, setPending] = useState<PendingCard[]>([]);
  const [busy, setBusy] = useState(false);
  const [citation, setCitation] = useState<Citation | null>(null);
  const nextId = useRef(1);

  const refreshDetail = useCallback((id: string) => api.customer(id).then(setDetail).catch(() => setDetail(null)), []);

  const startSession = useCallback(
    async (id: string) => {
      const { session_id } = await api.createSession(id);
      setSessionId(session_id);
      setItems([]);
      setTurns([]);
      setPending([]);
      setCitation(null);
      refreshDetail(id);
    },
    [refreshDetail],
  );

  useEffect(() => {
    api.health().then(setHealth).catch(() => setHealth(null));
    api.customers().then(setCustomers);
    startSession(DEFAULT_CUSTOMER);
  }, [startSession]);

  const push = (role: ChatItem["role"], text: string, citations?: Citation[]) =>
    setItems((prev) => [...prev, { id: nextId.current++, role, text, citations }]);

  const handleEvent = (turnId: number) => (e: AgentEvent) => {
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
      refreshDetail(customerId);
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
    startSession(id);
  };

  const reset = async () => {
    await api.reset();
    await startSession(customerId);
  };

  const isBusiness = customers.find((c) => c.customer_id === customerId)?.type === "business";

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
      />
      <div className="layout">
        <ChatPanel
          items={items}
          pending={pending}
          busy={busy}
          isBusiness={isBusiness}
          onSend={send}
          onDecide={decide}
          onOpenCitation={setCitation}
        />
        <div className="side">
          <StepsPanel turns={turns} />
          {citation && <CitationDrawer citation={citation} onClose={() => setCitation(null)} />}
        </div>
      </div>
    </div>
  );
}
