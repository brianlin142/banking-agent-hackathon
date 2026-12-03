import { useState } from "react";
import { api } from "../api";
import type { Citation, Proposal, ProposalSection } from "../types";
import { CitedText } from "./CitedText";
import { DataView } from "./DataView";

// 右側「建議書」分頁（F-26）：即時預覽；程式產生的表格＋Agent 寫的文字；理專可以直接改文字，改完自動重跑檢查。

function SectionView({ s, proposal, onOpenCitation, onChanged }: {
  s: ProposalSection;
  proposal: Proposal;
  onOpenCitation: (c: Citation) => void;
  onChanged: (p: Proposal, msg: string) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(s.text);
  const [saving, setSaving] = useState(false);
  const citations: Citation[] = Object.values(proposal.citations).map((p) => ({ id: p.id, valid: true, passage: p }));
  const save = async () => {
    setSaving(true);
    try {
      const r = await api.patchSection(proposal.proposal_id, s.section_id, draft);
      const c = r.compliance;
      const msg = c ? `已重新檢查：BLOCK ${c.block_count}、WARN ${c.warn_count}` : "已儲存";
      onChanged(r.proposal, r.section.problems.length ? `${msg}；這段有問題：${r.section.problems.map((p) => p.message).join("；")}` : msg);
      setEditing(false);
    } catch (e) {
      onChanged(proposal, `儲存失敗：${(e as Error).message}`);
    } finally {
      setSaving(false);
    }
  };
  const hasData = s.data && Object.keys(s.data).length > 0 && !["s1_profile"].includes(s.section_id);
  return (
    <section className={`p-section${s.check?.problems?.length ? " p-section-problem" : ""}`}>
      <h4>
        {s.title}
        {s.updated_by === "advisor" && <span className="tag tag-ok">理專修改</span>}
        {s.addresses.length > 0 && <span className="tag">說明 {s.addresses.join("、")}</span>}
      </h4>
      {s.section_id === "s1_profile" && s.data && Object.keys(s.data).length > 0 && <DataView data={s.data} />}
      {hasData && (
        <details className="p-data">
          <summary>程式計算結果</summary>
          <DataView data={s.data} />
        </details>
      )}
      {editing ? (
        <div className="p-edit">
          <textarea value={draft} onChange={(e) => setDraft(e.target.value)} rows={5} />
          <button className="btn-primary" disabled={saving} onClick={save}>
            儲存並重新檢查
          </button>
          <button className="btn-secondary" disabled={saving} onClick={() => setEditing(false)}>
            取消
          </button>
        </div>
      ) : (
        <>
          {s.text ? (
            <p className="p-text">
              <CitedText text={s.text} citations={citations} onOpen={onOpenCitation} />
            </p>
          ) : (
            s.writable && <p className="muted">（Agent 還沒寫這一段）</p>
          )}
          {s.writable && !proposal.locked && (
            <button className="link-button" onClick={() => { setDraft(s.text); setEditing(true); }}>
              ✎ 修改這一段
            </button>
          )}
        </>
      )}
      {s.check?.problems?.length ? (
        <ul className="p-problems">{s.check.problems.map((p, i) => <li key={i}>{p.message}</li>)}</ul>
      ) : null}
    </section>
  );
}

export function ProposalPanel({ proposal, onOpenCitation, onChanged }: {
  proposal: Proposal | null;
  onOpenCitation: (c: Citation) => void;
  onChanged: (p: Proposal, msg: string) => void;
}) {
  if (!proposal) return <div className="panel-pad muted">還沒有建議書。選一位客戶，請 Agent「幫我準備這位客戶下週面談的建議書」。</div>;
  const latest = proposal.compliance_history[proposal.compliance_history.length - 1];
  return (
    <div className="panel-pad proposal">
      <div className="p-head">
        <span className={`status status-${proposal.status}`}>{proposal.status_label}</span>
        <span className="muted">{proposal.proposal_id}</span>
        {latest && (
          <span className={`round ${latest.block_count ? "round-block" : "round-ok"}`}>
            合規：BLOCK {latest.block_count}・WARN {latest.warn_count}
          </span>
        )}
        <button className="btn-secondary" onClick={() => window.print()}>列印</button>
      </div>
      {proposal.sections.map((s) => (
        <SectionView key={`${s.section_id}-${s.text.length}-${s.updated_by}`} s={s} proposal={proposal}
          onOpenCitation={onOpenCitation} onChanged={onChanged} />
      ))}
    </div>
  );
}
