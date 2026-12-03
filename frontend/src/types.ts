// 後端 /api 的資料型別（對應 backend/app/main.py 與 backend/app/agent/loop.py 的事件）

export interface CustomerSummary {
  customer_id: string;
  type: "individual" | "business";
  name: string;
  subtitle: string;
}

export interface Account {
  account_id: string;
  account_number: string;
  type: string;
  balance: number;
}

export interface CustomerDetail {
  customer: Record<string, unknown> & { customer_id: string; name: string; type: string };
  accounts: Account[];
}

export interface Health {
  llm_provider: string;
  model: string;
  llm_error: string | null;
  as_of: string;
}

export interface CardField {
  label: string;
  value: string;
}

/** 知識庫段落（search_bank_docs 回傳的 passages，與 message 事件的 citations[].passage） */
export interface KBPassage {
  id: string;
  doc_id: string;
  title: string;
  category: string;
  version: string;
  effective_date: string;
  section: string;
  text: string;
}

/** 回覆中的一個引用：valid=false 代表這一輪沒有搜到這個 ID（出處無效） */
export interface Citation {
  id: string;
  valid: boolean;
  passage: KBPassage | null;
}

/** GET /api/kb/docs 的一筆（F-17） */
export interface KBDocSummary {
  doc_id: string;
  title: string;
  category: string;
  audience: string[];
  version: string;
  effective_date: string;
  passages: number;
}

/** GET /api/kb/docs/{doc_id}（F-17） */
export interface KBDocDetail extends KBDocSummary {
  body: string;
  passage_list: { id: string; section: string }[];
}

export type AgentEvent =
  | { type: "turn_start"; provider: string; model: string }
  | { type: "thought"; text: string }
  | { type: "tool_call"; call_id: string; tool: string; input: Record<string, unknown>; requires_confirmation: boolean }
  | { type: "tool_result"; call_id: string; tool: string; ok: boolean; summary: string; result: unknown; decision?: string }
  | { type: "confirmation_required"; action_id: string; call_id: string; tool: string; input: Record<string, unknown>; card: { title: string; fields: CardField[] } }
  | { type: "message"; text: string; citations: Citation[] }
  | { type: "error"; message: string }
  | { type: "done"; status: "completed" | "awaiting_confirmation" | "error" };

export interface ChatItem {
  id: number;
  role: "user" | "assistant" | "error";
  text: string;
  citations?: Citation[];
}

export interface PendingCard {
  action_id: string;
  title: string;
  fields: CardField[];
}
