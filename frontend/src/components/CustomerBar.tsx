import type { CustomerDetail, CustomerSummary, Health, Workflow } from "../types";

// 上方列：示範客戶切換、帳戶餘額、目前用哪個模型、重置（F-08）

interface Props {
  customers: CustomerSummary[];
  customerId: string;
  detail: CustomerDetail | null;
  health: Health | null;
  busy: boolean;
  onSwitch: (id: string) => void;
  onReset: () => void;
  workflows: Workflow[];
  workflowId: string;
  onWorkflow: (id: string) => void;
  role?: "advisor" | "supervisor";
  onRole?: (role: "advisor" | "supervisor") => void;
}

export function CustomerBar({ customers, customerId, detail, health, busy, onSwitch, onReset, workflows, workflowId, onWorkflow, role = "advisor", onRole }: Props) {
  const wealth = workflowId === "wealth_proposal";
  const credit = workflowId === "credit_memo";
  return (
    <header className="topbar">
      <div className="brand">
        <img className="brand-logo" src="/logo.svg" alt="" />{wealth || credit ? "金融 AI 工作台" : "AI 銀行代理"} <span className="muted">Demo・資料皆為虛構</span>
      </div>
      <label className="picker">
        流程
        <select value={workflowId} disabled={busy} onChange={(e) => onWorkflow(e.target.value)}>
          {workflows.map((w) => (
            <option key={w.workflow_id} value={w.workflow_id}>
              {w.name}
            </option>
          ))}
        </select>
      </label>
      {wealth || credit ? (
        <label className="picker">
          身分
          <select value={role} disabled={busy} onChange={(e) => onRole?.(e.target.value as "advisor" | "supervisor")}>
            <option value="advisor">{credit ? "RM：陳經理（虛構）" : "理專：周理專（虛構）"}</option>
            <option value="supervisor">{credit ? "審查部：林襄理（虛構）" : "主管：林主管（虛構）"}</option>
          </select>
        </label>
      ) : (
      <>
      <label className="picker">
        示範客戶
        <select value={customerId} disabled={busy} onChange={(e) => onSwitch(e.target.value)}>
          <optgroup label="個人">
            {customers.filter((c) => c.type === "individual").map((c) => (
              <option key={c.customer_id} value={c.customer_id}>
                {c.customer_id} {c.name}・{c.subtitle}
              </option>
            ))}
          </optgroup>
          <optgroup label="中小企業">
            {customers.filter((c) => c.type === "business").map((c) => (
              <option key={c.customer_id} value={c.customer_id}>
                {c.customer_id} {c.name}・{c.subtitle}
              </option>
            ))}
          </optgroup>
        </select>
      </label>
      <div className="accounts">
        {detail?.accounts.map((a) => (
          <span key={a.account_id} className="account-chip" title={a.account_number}>
            {a.type} NT${a.balance.toLocaleString()}
          </span>
        ))}
      </div>
      </>
      )}
      <div className="provider" title={health?.llm_error ?? ""}>
        LLM：{health ? `${health.llm_provider}${health.model ? ` (${health.model})` : ""}` : "…"}
        {health?.llm_error && <span className="badge badge-err">設定錯誤</span>}
      </div>
      <button className="btn-reset" disabled={busy} onClick={onReset}>
        重置 Demo
      </button>
    </header>
  );
}
