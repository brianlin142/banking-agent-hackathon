import { useEffect, useRef } from "react";
import type { AgentEvent } from "../types";

// 右側「Agent 步驟面板」（F-05）：把每一輪的事件逐步畫出來，讓評審看出 Agent 在辦事

export const TOOL_LABELS: Record<string, string> = {
  get_account_balance: "查帳戶餘額",
  get_recent_transactions: "查近期交易",
  calculate_spending_stats: "計算支出統計",
  list_payees: "查約定收款人",
  transfer_funds: "轉帳",
  search_bank_docs: "搜尋銀行文件",
  get_client_profile: "讀客戶概況",
  get_holdings: "讀持有部位",
  analyze_portfolio: "現況健檢",
  plan_goal: "目標試算",
  search_products: "篩選商品",
  build_allocation: "建立配置方案",
  run_stress_test: "壓力測試",
  write_section: "寫建議書段落",
  check_compliance: "合規檢查",
  submit_for_review: "送出主管覆核",
  get_proposal: "讀目前建議書",
  transcribe_meeting: "錄音轉逐字稿",
  summarize_meeting: "整理面談重點",
};

export interface Turn {
  id: number;
  question: string;
  events: AgentEvent[];
}

function Step({ event, results }: { event: AgentEvent; results: Map<string, Extract<AgentEvent, { type: "tool_result" }>> }) {
  switch (event.type) {
    case "turn_start":
      return <div className="step step-meta">模型：{event.provider} / {event.model}</div>;
    case "thought":
      return (
        <div className="step step-thought">
          <span className="badge">想做什麼</span>
          <p>{event.text}</p>
        </div>
      );
    case "tool_call": {
      const result = results.get(event.call_id);
      return (
        <div className={`step step-tool ${result ? (result.ok ? "ok" : "fail") : "running"}`}>
          <span className="badge">呼叫工具</span>
          <strong>{TOOL_LABELS[event.tool] ?? event.tool}</strong> <code>{event.tool}</code>
          {event.requires_confirmation && <span className="badge badge-warn">需確認</span>}
          {event.tool === "search_bank_docs" ? (
            <div className="step-query">查詢：「{String(event.input.query ?? "")}」</div>
          ) : (
            <pre>{JSON.stringify(event.input, null, 1)}</pre>
          )}
          <div className="step-result">
            {result ? `→ ${result.summary}` : event.requires_confirmation ? "→ 等待使用者確認…" : "→ 執行中…"}
          </div>
        </div>
      );
    }
    case "confirmation_required":
      return (
        <div className="step step-confirm">
          <span className="badge badge-warn">等待確認</span>
          <p>{event.card.title}：已暫停，使用者按「確認」才會執行</p>
        </div>
      );
    case "message":
      return (
        <div className="step step-message">
          <span className="badge">回覆使用者</span>
        </div>
      );
    case "error":
      return (
        <div className="step step-error">
          <span className="badge badge-err">錯誤</span>
          <p>{event.message}</p>
        </div>
      );
    default:
      return null;
  }
}

export function StepsPanel({ turns }: { turns: Turn[] }) {
  const bottom = useRef<HTMLDivElement>(null);
  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [turns]);
  return (
    <aside className="steps">
      <h2>Agent 步驟</h2>
      {turns.length === 0 && <p className="muted">送出問題後，這裡會即時顯示 Agent 每一步：想做什麼、呼叫哪個工具、參數與結果。</p>}
      {turns.map((turn) => {
        const results = new Map<string, Extract<AgentEvent, { type: "tool_result" }>>();
        turn.events.forEach((e) => e.type === "tool_result" && results.set(e.call_id, e));
        return (
          <section key={turn.id} className="turn">
            <div className="turn-q">「{turn.question}」</div>
            {turn.events.map((e, i) => (
              <Step key={i} event={e} results={results} />
            ))}
          </section>
        );
      })}
      <div ref={bottom} />
    </aside>
  );
}
