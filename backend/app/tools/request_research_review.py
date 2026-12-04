"""流程 E：AI 審稿員（F-169，沿用流程 A 的 request_ai_review 機制、換一份提示詞）。審稿員經 LLM 閘道跑一次，
**工具清單是空的**（REVIEWER_TOOLS＝()，只讀、只提問），只看報告快照（ResearchReport.reviewer_view()）。
模型回覆格式不合時改用規則題目並標 source=rules。研究員在「審稿意見」卡片回覆（POST .../review/{qid}/answer）；Agent 不能替研究員回答。"""
from __future__ import annotations

from ..bank.store import BankError
from . import research_workbench as rw
from .registry import Tool, ToolContext

REVIEWER_TOOLS = rw.REVIEWER_TOOLS


def review(r) -> dict:
    r.require_editable()
    check = r.latest_check
    if not check:
        raise BankError("先跑 check_research；沒有 BLOCK 之後才請 AI 審稿員審稿")
    if check.get("block_count"):
        raise BankError("規則檢查還有 BLOCK：先修正，再請 AI 審稿員審稿")
    return rw.run_review(r)


def handler(args: dict, ctx: ToolContext) -> dict:
    r = rw.report_of(ctx)
    result = review(r)
    result["next"] = "把題目摘要告訴研究員，請研究員在「審稿意見」分頁逐題回覆或直接改段落；你不能替研究員回答。"
    result["_events"] = [{"type": "review_questions", "proposal_id": r.report_id, "report_id": r.report_id,
                          "questions": result["questions"]}, rw.section_event(r, [])]
    return result


def summarize(res: dict) -> str:
    return f"AI 審稿員提出 {len(res['questions'])} 題（high {res['high_count']}）" + ("，規則產生" if res["source"] == "rules" else "")


TOOL = Tool(
    name="request_research_review",
    description="【流程 E 投研】請 AI 審稿員（資深研究主管角色、只讀）審這份月報，產出 3～6 個問題（嚴重度、段落、證據）。規則檢查沒有 BLOCK 後才能呼叫。題目由研究員回覆，你不能替研究員回答。",
    input_schema={"type": "object", "properties": {}},
    requires_confirmation=False, handler=handler, summarize=summarize,
)
