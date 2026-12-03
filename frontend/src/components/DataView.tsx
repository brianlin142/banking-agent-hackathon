// 程式產生的建議書資料（工具結果）的通用顯示：純量 → 兩欄表；物件陣列 → 表格。
// 數字：0～1 之間且鍵名像比例的顯示成百分比，大數字加千分位。不解析 HTML。

const PCT_KEYS = /(return|volatility|drawdown|worst|weight|ratio|pct|share|_12m|rate)/i;
const HIDE = new Set(["note", "_events", "doc_id", "assumptions"]);

export function fmt(key: string, v: unknown): string {
  if (v === null || v === undefined) return "—";
  if (typeof v === "number") {
    if (PCT_KEYS.test(key) && Math.abs(v) <= 1.5 && !Number.isInteger(v)) return `${(v * 100).toFixed(1)}%`;
    return Number.isInteger(v) ? v.toLocaleString() : v.toLocaleString(undefined, { maximumFractionDigits: 2 });
  }
  if (typeof v === "boolean") return v ? "是" : "否";
  if (Array.isArray(v)) return v.map((x) => (typeof x === "object" && x !== null ? JSON.stringify(x) : String(x))).join("、");
  if (typeof v === "object") return Object.entries(v as Record<string, unknown>).map(([k, x]) => `${k} ${fmt(k, x)}`).join("、");
  return String(v);
}

function Table({ rows }: { rows: Record<string, unknown>[] }) {
  const cols = Array.from(new Set(rows.flatMap((r) => Object.keys(r)))).filter((c) => !HIDE.has(c)).slice(0, 8);
  return (
    <table className="md-table data-table">
      <thead>
        <tr>{cols.map((c) => <th key={c}>{c}</th>)}</tr>
      </thead>
      <tbody>
        {rows.map((r, i) => (
          <tr key={i}>{cols.map((c) => <td key={c}>{fmt(c, r[c])}</td>)}</tr>
        ))}
      </tbody>
    </table>
  );
}

export function DataView({ data, depth = 0 }: { data: Record<string, unknown>; depth?: number }) {
  const scalars: [string, unknown][] = [];
  const blocks: React.ReactNode[] = [];
  for (const [k, v] of Object.entries(data)) {
    if (HIDE.has(k)) continue;
    if (Array.isArray(v) && v.length && typeof v[0] === "object" && v[0] !== null) {
      blocks.push(
        <div key={k} className="data-block">
          <div className="drawer-label">{k}</div>
          <Table rows={v as Record<string, unknown>[]} />
        </div>,
      );
    } else if (v && typeof v === "object" && !Array.isArray(v) && depth < 1 && Object.keys(v).length > 3) {
      blocks.push(
        <div key={k} className="data-block">
          <div className="drawer-label">{k}</div>
          <DataView data={v as Record<string, unknown>} depth={depth + 1} />
        </div>,
      );
    } else {
      scalars.push([k, v]);
    }
  }
  return (
    <div className="data-view">
      {scalars.length > 0 && (
        <dl className="drawer-meta">
          {scalars.map(([k, v]) => [<dt key={`t${k}`}>{k}</dt>, <dd key={`d${k}`}>{fmt(k, v)}</dd>])}
        </dl>
      )}
      {blocks}
    </div>
  );
}
