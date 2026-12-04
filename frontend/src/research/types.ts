// 流程 E 投研報告的介面約定（README 第 17 節，F-160～F-174）。
// 前端子代理（E3）依變更文件先定義；正本是 backend/app/research/types.py，合併時以後端為準對齊欄位名。子代理只能「加」。

import type { AgentEvent, CardField } from "../types";

export type RsSeverity = "BLOCK" | "WARN" | "INFO";
/** 月報狀態：起草中 → 審稿中 → 待法遵（客戶版）→ 待發布 → 已發布 */
export type ReportStatus = "drafting" | "reviewing" | "pending_compliance" | "pending_publish" | "published";
export type Stance = "overweight" | "neutral" | "underweight";
/** 6 個資產類別（F-167） */
export type AssetClass = "tw_eq" | "us_eq" | "em_eq" | "ig_bond" | "hy_bond" | "usd";
export type Edition = "advisor" | "client";

/** 一個可引用的事實（數字一定由程式算；F-162、F-165）。ID 例如 D-GL_IG-1M、CH-01-US_EQ */
export interface RsFact {
  fact_id: string;
  label: string;          // 「示範美國投資等級債指數 11 月報酬」
  value: number | string;
  display: string;        // 「+3.3%」
  method: string;         // 「月報酬；資料 market_monthly.json」
  source: string;         // 資料來源標籤
  as_of: string;          // 2026-11-30
}

/** 新聞與事件（F-164，ID N-11-xx） */
export interface RsNews {
  news_id: string;
  date: string;
  title: string;
  body: string;
  topics: string[];
  assets: string[];
  source_label: string;
  cited: boolean;         // 本報告有引用
}

/** 總經數據（F-164，ID MC-xx） */
export interface RsMacro {
  indicator_id: string;
  name: string;
  latest: number;
  previous: number;
  unit: string;
  released_on: string;
  cited: boolean;
}

/** 市場快照一列（F-162，get_market_snapshot） */
export interface SnapshotRow {
  index_id: string;       // GL_IG…（含匯率 USDTWD）
  name: string;
  ret_1m: number;         // 小數，0.033＝3.3%
  ret_3m: number;
  ret_ytd: number;
  ret_1y: number;
  vol_1y: number;
  max_drawdown: number;
  rank_1m: number;
}

/** 顯著變動（F-163，detect_moves） */
export interface Move {
  move_id: string;
  kind: "sigma" | "combo";  // 單一指數超過門檻／組合訊號
  index_id: string | null;
  name: string;
  ret_1m: number | null;
  z: number | null;          // 幾個標準差
  message: string;           // 一句話
  fact_ids: string[];
}

/** 圖表規格（F-165，make_chart）：前端用 SVG 畫 */
export interface ChartSpec {
  chart_id: string;          // CH-01
  type: "bar" | "line";
  title: string;
  unit: "%" | string;
  x_labels: string[];        // bar：類別；line：月份
  series: { name: string; values: number[] }[];  // 數值單位同 unit（% 已乘 100）
  source: string;
  as_of: string;
  fact_ids: string[];
}

/** 資產觀點表一列（F-167，propose_house_view） */
export interface HouseViewRow {
  asset: AssetClass;
  name: string;              // 台股、美股…
  prev: Stance;              // 上月（house_view_prev.json）
  prev_reason: string;
  stance: Stance;            // 本月
  reason: string;
  evidence: string[];        // 證據 ID（D-、N-、MC-）
  changed: boolean;
  ok: boolean;               // R-RS06 通過
  problem: string;           // 不通過時一句話（「證據不足：1 個，至少 2 個」）
  edited_by: "agent" | "researcher";
}

/** 事實區的一句：每句要有出處（R-RS02） */
export interface RsSentence {
  text: string;
  sources: string[];
}

export interface SectionProblem {
  rule_id: string;
  severity: RsSeverity;
  message: string;
  quote?: string;
}

/** 月報一段（第 10 節）：事實區與研究員觀點區分開（鐵律 25） */
export interface RsSection {
  section_id: string;        // 「01」…「07」、「90」（附錄）
  no: number;
  title: string;
  cite_id: string;           // 發布後在知識庫的段落 ID：RS-2026-11-03
  advisor_only: boolean;     // 第 7 段理專面談重點
  facts: RsSentence[];       // 事實
  view: string;              // 研究員觀點
  chart_ids: string[];
  table: { columns: string[]; rows: (string | number)[][]; source: string } | null;
  updated_by: "agent" | "researcher";
  problems: SectionProblem[];
}

/** 一條規則的結果（R-RS01～R-RS10，check_research；格式同 B 的 check_compliance） */
export interface RsRuleResult {
  rule_id: string;
  title: string;
  severity: RsSeverity;
  status: "pass" | "fail";
  message: string;
  section_id: string | null;
  quote: string | null;
  basis: string;             // 依據（一句）
}

export interface RsCheck {
  round: number;
  checked_at: string;
  edition: Edition;
  results: RsRuleResult[];
  block_count: number;
  warn_count: number;
}

/** AI 審稿員的一題（F-169；沿用 A 的 ReviewQuestion 再加 resolution） */
export interface RsReviewQuestion {
  question_id: string;       // RQ-01
  severity: "high" | "medium" | "low";
  section_id: string;
  question: string;
  evidence: string[];        // 證據 ID
  answer: string | null;
  answered_by: string | null;
  answered_at: string | null;
  resolution: "open" | "answered" | "edited";
}

/** 客戶版（F-170）：送流程 C 的共用法遵關卡 */
export interface ClientVersion {
  sections: RsSection[];
  disclaimers: string[];
  generated_at: string;
  compliance_case_id: string | null;     // CP-00x
  compliance_status: "none" | "reviewing" | "signed";
  conclusion: "approve" | "conditional" | "reject" | null;
  conclusion_label: string;               // 「修改後同意」
  revised: boolean;                        // 已換成法遵修訂稿
  check: RsCheck | null;
}

/** 發布（F-171、F-172） */
export interface PublishInfo {
  requested_by: string | null;
  requested_at: string | null;
  pending_action: { action_id: string; title: string; fields: CardField[]; notice?: string } | null;
  published_by: string | null;
  published_at: string | null;
  kb_doc_id: string | null;               // RS-2026-11
}

/** 發布關卡（後端算；前端只顯示） */
export interface PublishGates {
  block_count: number;
  high_open: number;
  compliance_ok: boolean;
  can_publish: boolean;
  reasons: string[];                       // 不能發布的原因，一句一條
}

/** 月報本體（GET /api/research/reports/{id}） */
export interface ResearchReport {
  report_id: string;          // RS-2026-11
  title: string;              // 2026 年 11 月市場月報
  kind: "monthly";
  as_of: string;              // 2026-11-30
  author: string;
  status: ReportStatus;
  status_label: string;
  locked: boolean;
  ai_disclaimer: string;
  session_id: string;         // 「問 AI」與確認卡用
  sections: RsSection[];      // 理專版
  client_version: ClientVersion | null;
  facts: Record<string, RsFact>;
  news: RsNews[];
  macro: RsMacro[];
  snapshot: SnapshotRow[];
  moves: Move[];
  charts: ChartSpec[];
  house_view: HouseViewRow[];
  check: RsCheck | null;      // 最新一次（理專版）
  check_history: RsCheck[];
  review_questions: RsReviewQuestion[];
  publish: PublishInfo;
  gates: PublishGates;
}

/** 報告清單一列（GET /api/research/reports） */
export interface ReportSummary {
  report_id: string;
  title: string;
  as_of: string;
  status: ReportStatus;
  status_label: string;
  block_count: number | null;
  high_open: number | null;
  compliance_status: ClientVersion["compliance_status"];
}

/** 串流事件（跟 /api/chat 同一條 NDJSON；其他照舊 AgentEvent） */
export type ResearchEvent =
  | { type: "report_progress"; step: number; label: string; done: boolean }
  | { type: "section_updated"; report_id: string; section: RsSection; edition?: Edition }
  | { type: "house_view_updated"; report_id: string; house_view: HouseViewRow[] }
  | { type: "check_result"; report_id: string; result: RsCheck }
  | { type: "review_questions"; report_id: string; questions: RsReviewQuestion[] }
  | { type: "report_updated"; report: ResearchReport }
  | AgentEvent;

export const STANCE_LABEL: Record<Stance, string> = { overweight: "加碼", neutral: "中立", underweight: "減碼" };
