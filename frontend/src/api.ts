import type {
  AgentEvent,
  CloudStatus,
  CustomerDetail,
  CustomerSummary,
  Health,
  KBDocDetail,
  KBDocSummary,
  AuditEntry,
  CreditCase,
  CreditQueueRow,
  ReviewQuestion,
  Proposal,
  ReviewRow,
  UploadInfo,
  ComplianceResult,
  WealthClient,
  Workflow,
} from "./types";

async function json<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail ?? `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => fetch("/api/health").then((r) => json<Health>(r)),
  customers: () => fetch("/api/customers").then((r) => json<CustomerSummary[]>(r)),
  customer: (id: string) => fetch(`/api/customers/${id}`).then((r) => json<CustomerDetail>(r)),
  createSession: (customer_id: string, workflow_id?: string) =>
    fetch("/api/sessions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ customer_id, workflow_id }),
    }).then((r) => json<{ session_id: string; workflow_id: string }>(r)),
  workflows: () => fetch("/api/workflows").then((r) => json<Workflow[]>(r)),
  wealthClients: () => fetch("/api/wealth/clients").then((r) => json<WealthClient[]>(r)),
  creditCases: () => fetch("/api/credit/cases").then((r) => json<CreditCase[]>(r)),
  creditAnswer: (reportId: string, questionId: string, answer: string) =>
    fetch(`/api/credit/reports/${encodeURIComponent(reportId)}/review/${encodeURIComponent(questionId)}/answer`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ answer }),
    }).then((r) => json<{ question: ReviewQuestion; compliance: ComplianceResult | null; proposal: Proposal }>(r)),
  creditQueue: () => fetch("/api/credit/queue").then((r) => json<CreditQueueRow[]>(r)),
  creditReport: (reportId: string) => fetch(`/api/credit/reports/${encodeURIComponent(reportId)}`).then((r) => json<Proposal>(r)),
  creditDecision: (reportId: string, decision: "approve" | "conditional" | "return", comment: string, conditions: string[]) =>
    fetch(`/api/credit/reports/${encodeURIComponent(reportId)}/decision`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ decision, comment, conditions }),
    }).then((r) => json<{ proposal: Proposal; audit: AuditEntry[] }>(r)),
  creditAudit: (reportId: string) => fetch(`/api/credit/reports/${encodeURIComponent(reportId)}/audit`).then((r) => json<AuditEntry[]>(r)),
  patchSection: (proposalId: string, sectionId: string, text: string, kind?: string) =>
    fetch(`${kind === "credit" ? "/api/credit/reports/" : "/api/proposals/"}${encodeURIComponent(proposalId)}/sections/${encodeURIComponent(sectionId)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    }).then((r) =>
      json<{ section: { status: string; problems: { message: string }[] }; compliance: ComplianceResult | null; proposal: Proposal }>(r),
    ),
  proposal: (proposalId: string) => fetch(`/api/proposals/${encodeURIComponent(proposalId)}`).then((r) => json<Proposal>(r)),
  reviewQueue: () => fetch("/api/review/queue").then((r) => json<ReviewRow[]>(r)),
  review: (proposalId: string, decision: "approve" | "return", comment: string) =>
    fetch(`/api/proposals/${encodeURIComponent(proposalId)}/review`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ decision, comment }),
    }).then((r) => json<{ proposal: Proposal; audit: AuditEntry[] }>(r)),
  audit: (proposalId: string) => fetch(`/api/proposals/${encodeURIComponent(proposalId)}/audit`).then((r) => json<AuditEntry[]>(r)),
  cloudStatus: () => fetch("/api/cloud/status").then((r) => json<CloudStatus>(r)),
  cloudRefresh: () => fetch("/api/cloud/status/refresh", { method: "POST" }).then((r) => json<CloudStatus>(r)),
  upload: (file: File, sessionId: string) => {
    const form = new FormData();
    form.append("file", file);
    form.append("session_id", sessionId);
    return fetch("/api/uploads", { method: "POST", body: form }).then((r) => json<UploadInfo>(r));
  },
  kbDocs: () => fetch("/api/kb/docs").then((r) => json<KBDocSummary[]>(r)),
  kbDoc: (docId: string) => fetch(`/api/kb/docs/${encodeURIComponent(docId)}`).then((r) => json<KBDocDetail>(r)),
  reset: () => fetch("/api/reset", { method: "POST" }).then((r) => json<{ status: string }>(r)),
};

/** POST 之後逐行讀 NDJSON 事件，每讀到一個就呼叫 onEvent（步驟面板即時更新）。 */
export async function streamEvents(url: string, body: unknown, onEvent: (e: AgentEvent) => void): Promise<void> {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok || !res.body) {
    const detail = await res.json().catch(() => ({}));
    throw new Error(detail.detail ?? `HTTP ${res.status}`);
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let nl: number;
    while ((nl = buffer.indexOf("\n")) >= 0) {
      const line = buffer.slice(0, nl).trim();
      buffer = buffer.slice(nl + 1);
      if (line) onEvent(JSON.parse(line) as AgentEvent);
    }
  }
  if (buffer.trim()) onEvent(JSON.parse(buffer) as AgentEvent);
}
