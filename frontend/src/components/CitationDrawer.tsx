import type { Citation } from "../types";

// 右側出處抽屜（F-13）：文件名、版本、生效日、章節路徑與那一段原文（標亮）

const cells = (line: string) => line.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
const isSeparator = (line: string) => /^\|?\s*:?-{2,}/.test(line.trim());

/** 段落原文：markdown 表格畫成表格，其他照原文顯示 */
function PassageBody({ text }: { text: string }) {
  const out: React.ReactNode[] = [];
  const lines = text.split("\n");
  for (let i = 0; i < lines.length; ) {
    if (lines[i].trim().startsWith("|")) {
      const start = i;
      const rows: string[] = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) rows.push(lines[i++]);
      const [head, ...rest] = rows;
      const body = rest.filter((r) => !isSeparator(r));
      out.push(
        <table key={`t${start}`} className="passage-table">
          <thead>
            <tr>{cells(head).map((c, j) => <th key={j}>{c}</th>)}</tr>
          </thead>
          <tbody>
            {body.map((r, k) => (
              <tr key={k}>{cells(r).map((c, j) => <td key={j}>{c}</td>)}</tr>
            ))}
          </tbody>
        </table>,
      );
    } else {
      const start = i;
      while (i < lines.length && !lines[i].trim().startsWith("|")) i++;
      const chunk = lines.slice(start, i).join("\n").trim();
      if (chunk) out.push(<p key={`p${start}`} className="passage-text">{chunk}</p>);
    }
  }
  return <div className="passage">{out}</div>;
}

export function CitationDrawer({ citation, onClose }: { citation: Citation; onClose: () => void }) {
  const p = citation.passage;
  return (
    <div className="drawer" role="dialog" aria-label={`出處 ${citation.id}`}>
      <div className="drawer-head">
        <span className="cite">{citation.id}</span>
        <button className="drawer-close" onClick={onClose} aria-label="關閉">
          ✕
        </button>
      </div>
      {p ? (
        <>
          <h3>{p.title}</h3>
          <dl className="drawer-meta">
            <dt>文件</dt>
            <dd>{p.doc_id}</dd>
            <dt>版本</dt>
            <dd>{p.version}</dd>
            <dt>生效日</dt>
            <dd>{p.effective_date}</dd>
            <dt>章節</dt>
            <dd>{p.section}</dd>
          </dl>
          <div className="drawer-label">引用的段落</div>
          <PassageBody key={p.id} text={p.text} />
          <p className="muted">示範銀行文件，內容皆為虛構。</p>
        </>
      ) : (
        <p className="muted">這一輪沒有搜到這個出處，可能是模型寫錯了 ID。</p>
      )}
    </div>
  );
}
