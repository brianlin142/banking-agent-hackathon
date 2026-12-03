import { useEffect, useRef, useState } from "react";
import type { ChatItem, Citation, PendingCard } from "../types";
import { CitedText } from "./CitedText";
import { ConfirmCard } from "./ConfirmCard";

// 左側對話區（F-05）

const SAMPLES = ["我的帳戶還有多少錢？", "幫我分析最近三個月的支出", "跨行轉帳手續費多少？一天最多能轉多少？", "幫我轉 5000 給媽媽"];
const BUSINESS_SAMPLES = ["公司帳戶還有多少錢？", "中小企業週轉金貸款的申請條件？", "DM-LN-102 是什麼表單？", "幫我轉 20000 給主要供應商"];

interface Props {
  items: ChatItem[];
  pending: PendingCard[];
  busy: boolean;
  isBusiness: boolean;
  onSend: (text: string) => void;
  onDecide: (actionId: string, approve: boolean) => void;
  onOpenCitation: (c: Citation) => void;
}

export function ChatPanel({ items, pending, busy, isBusiness, onSend, onDecide, onOpenCitation }: Props) {
  const [text, setText] = useState("");
  const bottom = useRef<HTMLDivElement>(null);
  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth" });
  }, [items, pending, busy]);

  const send = (value: string) => {
    if (!value.trim() || busy) return;
    onSend(value.trim());
    setText("");
  };

  return (
    <main className="chat">
      <div className="messages">
        {items.length === 0 && <p className="muted">直接用中文告訴 Agent 你想辦什麼事，或點下面的範例。</p>}
        {items.map((m) => (
          <div key={m.id} className={`bubble bubble-${m.role}`}>
            {m.role === "assistant" ? <CitedText text={m.text} citations={m.citations ?? []} onOpen={onOpenCitation} /> : m.text}
          </div>
        ))}
        {pending.map((card) => (
          <ConfirmCard key={card.action_id} card={card} busy={busy} onDecide={(ok) => onDecide(card.action_id, ok)} />
        ))}
        {busy && <div className="typing">Agent 處理中…</div>}
        <div ref={bottom} />
      </div>
      <div className="samples">
        {(isBusiness ? BUSINESS_SAMPLES : SAMPLES).map((s) => (
          <button key={s} disabled={busy} onClick={() => send(s)}>
            {s}
          </button>
        ))}
      </div>
      <form
        className="composer"
        onSubmit={(e) => {
          e.preventDefault();
          send(text);
        }}
      >
        <input value={text} onChange={(e) => setText(e.target.value)} placeholder="輸入你想辦的事…" disabled={busy} />
        <button type="submit" disabled={busy || !text.trim()}>
          送出
        </button>
      </form>
    </main>
  );
}
