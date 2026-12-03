import type { WealthClient } from "../types";

// 流程 B 左側：理專的客戶清單（F-26）：姓名、年齡、風險屬性、KYC 狀態、高齡標記

const KYC_LABEL = { valid: "KYC 有效", expiring: "KYC 快到期", expired: "KYC 過期" } as const;

export function WealthClientList({ clients, selected, busy, onSelect }: {
  clients: WealthClient[];
  selected: string;
  busy: boolean;
  onSelect: (id: string) => void;
}) {
  return (
    <nav className="client-list">
      <h2>我的客戶</h2>
      {clients.map((c) => (
        <button key={c.customer_id} disabled={busy} className={`client-item${c.customer_id === selected ? " active" : ""}`}
          onClick={() => onSelect(c.customer_id)}>
          <span className="client-name">
            {c.name}
            {c.is_elderly && <span className="tag tag-elderly">高齡</span>}
          </span>
          <span className="client-meta">
            {c.age} 歲・{c.risk_profile}型・<span className={`kyc kyc-${c.kyc_status}`}>{KYC_LABEL[c.kyc_status]}</span>
          </span>
        </button>
      ))}
    </nav>
  );
}
