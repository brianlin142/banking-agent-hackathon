// 投研報告 API（README 17.x）：用 api.ts 的 authFetch／streamEvents 包，不改 api.ts。
// 網址帶 ?demo=1（#/research?demo=1 或 /?demo=1#/research）時改用 mock.ts 的假資料，後端沒好也能走完 demo 腳本。
import { ApiError, authFetch, streamEvents } from "../api";
import { mockApi } from "./mock";
import type { AssetClass, Edition, ReportSummary, ResearchEvent, ResearchReport, Stance } from "./types";

const BASE = "/api/research/reports";
const enc = encodeURIComponent;

async function json<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    const d = body.detail;
    if (d && typeof d === "object") throw new ApiError(d.detail ?? `HTTP ${res.status}`, res.status, d.code);
    throw new ApiError(d ?? `HTTP ${res.status}`, res.status);
  }
  return res.json() as Promise<T>;
}

const send = (url: string, method: string, body?: unknown) =>
  authFetch(url, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });

export type StreamKind = "draft" | "review" | "client" | "publish";

export interface ResearchApi {
  list(): Promise<ReportSummary[]>;
  get(reportId: string): Promise<ResearchReport>;
  /** ＋ 新報告（P0 只有市場月報） */
  create(body: { kind: "monthly"; as_of: string }): Promise<ResearchReport>;
  /** 研究員改段落（事實句或觀點）→ 後端自動重跑 check_research */
  patchSection(reportId: string, sectionId: string, body: { view?: string; facts?: { text: string; sources: string[] }[]; edition?: Edition }): Promise<ResearchReport>;
  /** 研究員改觀點表一列（R-RS06 重檢） */
  patchHouseView(reportId: string, asset: AssetClass, body: { stance: Stance; reason: string; evidence: string[] }): Promise<ResearchReport>;
  /** 研究員回覆 AI 審稿員的一題 */
  answerQuestion(reportId: string, questionId: string, answer: string): Promise<ResearchReport>;
  /** 按鈕驅動的 Agent 動作（NDJSON 串流）：AI 起草／AI 審稿／產生客戶版並送法遵／送主管發布（確認卡） */
  run(kind: StreamKind, reportId: string, onEvent: (e: ResearchEvent) => void): Promise<void>;
  /** 「重寫這段」：Agent 只重寫一段（NDJSON） */
  rewrite(reportId: string, sectionId: string, instruction: string, onEvent: (e: ResearchEvent) => void): Promise<void>;
  /** 確認卡（發布只有研究主管能按確認）：沿用 /api/actions/{id} */
  decide(actionId: string, sessionId: string, approve: boolean, onEvent: (e: ResearchEvent) => void): Promise<void>;
  /** 右下角「問 AI」：沿用 /api/chat，session 用報告的 session_id */
  chat(sessionId: string, message: string, onEvent: (e: ResearchEvent) => void): Promise<void>;
}

const RUN_PATH: Record<StreamKind, string> = {
  draft: "draft",
  review: "review",
  client: "client-version",
  publish: "publish",
};

const realApi: ResearchApi = {
  list: () => authFetch(BASE).then((r) => json<ReportSummary[]>(r)),
  get: (id) => authFetch(`${BASE}/${enc(id)}`).then((r) => json<ResearchReport>(r)),
  create: (body) => send(BASE, "POST", body).then((r) => json<ResearchReport>(r)),
  patchSection: (id, sid, body) => send(`${BASE}/${enc(id)}/sections/${enc(sid)}`, "PATCH", body).then((r) => json<ResearchReport>(r)),
  patchHouseView: (id, asset, body) => send(`${BASE}/${enc(id)}/house-view/${enc(asset)}`, "PATCH", body).then((r) => json<ResearchReport>(r)),
  answerQuestion: (id, qid, answer) =>
    send(`${BASE}/${enc(id)}/review/${enc(qid)}/answer`, "POST", { answer }).then((r) => json<ResearchReport>(r)),
  run: (kind, id, onEvent) => streamEvents(`${BASE}/${enc(id)}/${RUN_PATH[kind]}`, {}, (e) => onEvent(e as ResearchEvent)),
  rewrite: (id, sid, instruction, onEvent) =>
    streamEvents(`${BASE}/${enc(id)}/sections/${enc(sid)}/rewrite`, { instruction }, (e) => onEvent(e as ResearchEvent)),
  decide: (actionId, sessionId, approve, onEvent) =>
    streamEvents(`/api/actions/${enc(actionId)}`, { session_id: sessionId, approve }, (e) => onEvent(e as ResearchEvent)),
  chat: (sessionId, message, onEvent) => streamEvents("/api/chat", { session_id: sessionId, message }, (e) => onEvent(e as ResearchEvent)),
};

/** ?demo=1：網址列的 query 或 hash 裡的 query 都算 */
export function isDemo(params?: Record<string, string>): boolean {
  if (params?.demo === "1") return true;
  if (new URLSearchParams(window.location.search).get("demo") === "1") return true;
  const q = window.location.hash.split("?")[1] ?? "";
  return new URLSearchParams(q).get("demo") === "1";
}

export function researchApi(demo: boolean): ResearchApi {
  return demo ? mockApi : realApi;
}
