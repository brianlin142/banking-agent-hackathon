"""流程 E：寫月報段落（F-166，鐵律 25）。每段分「事實」與「研究員觀點」兩區：事實句要標出處 [ID]，數字要能在工具結果找到；
觀點區不出現新數字。寫入前檢查數字追溯與出處 ID（沒過就退回給 Agent）；價位預測、確定性用語等由 check_research 檢查。
研究員在畫面上改字走 PATCH /api/research/reports/{id}/sections/{section_id}，用同一個檢查。"""
from __future__ import annotations

from . import research_workbench as rw
from .registry import Tool, ToolContext


def handler(args: dict, ctx: ToolContext) -> dict:
    r = rw.report_of(ctx)
    r.require_editable()
    res = rw.apply_section(r, args["section_id"], args.get("facts_text", ""), args.get("view_text", ""), "agent")
    events = [e for e in [r.mark_progress("write_report_section")] if e]
    if res["status"] != "rejected":
        events.append(rw.section_event(r, [args["section_id"]]))
    res["_events"] = events
    return res


def summarize(res: dict) -> str:
    if res["status"] == "rejected":
        return f"{res['section_id']} 退回：" + "；".join(p["message"] for p in res["problems"][:2])
    return f"{res['section_id']} 已寫入"


TOOL = Tool(
    name="write_report_section",
    description="【流程 E 投研】寫月報的一段。section_id：rs1_highlights 一頁重點（3 點，每點事實＋出處）、rs2_market 市場回顧、rs3_macro 總經與事件、"
                "rs4_moves 顯著變動的可能原因（不確定就寫「原因待觀察」）、rs5_views 觀點變更理由、rs6_risks 風險情境說明、rs7_talking 理專面談重點（3～5 點，只在理專版）。"
                "facts_text＝事實區（每句標出處 [N-11-03]／[MC-01]／[D-GL_IG-1M]）；view_text＝研究員觀點區（用「我們認為」「可能」，不出現新數字、不預測價位）。"
                "數字必須來自工具結果；出處 ID 要存在；沒過會退回並說明原因。",
    input_schema={"type": "object", "properties": {
        "section_id": {"type": "string", "enum": list(rw.WRITABLE)},
        "facts_text": {"type": "string"}, "view_text": {"type": "string"}}, "required": ["section_id"]},
    requires_confirmation=False, handler=handler, summarize=summarize,
)
