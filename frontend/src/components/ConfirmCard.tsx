import type { PendingCard } from "../types";

// 動作確認卡（F-06）：會動到錢的工具一律先停在這裡，使用者按確認才執行

export function ConfirmCard({ card, busy, onDecide }: { card: PendingCard; busy: boolean; onDecide: (approve: boolean) => void }) {
  return (
    <div className="confirm-card" role="dialog" aria-label={card.title}>
      <div className="confirm-title">{card.title}</div>
      <dl>
        {card.fields.map((f) => (
          <div key={f.label} className="confirm-row">
            <dt>{f.label}</dt>
            <dd>{f.value}</dd>
          </div>
        ))}
      </dl>
      <div className="confirm-actions">
        <button className="btn-cancel" disabled={busy} onClick={() => onDecide(false)}>
          取消
        </button>
        <button className="btn-confirm" disabled={busy} onClick={() => onDecide(true)}>
          確認執行
        </button>
      </div>
    </div>
  );
}
