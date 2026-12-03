"""流程 B：寫入建議書文字段落（F-24）。寫入前檢查：數字追溯（R-W14）、禁用語（R-W13）、引用 ID 存在。
沒過就不寫入，把問題回給 Agent 修改（架構鐵律 8）。理專在畫面上改字走 PATCH API，用同一個檢查。"""
from __future__ import annotations

from ..kb.citations import find_citations
from ..wealth import workbench as wb
from ..wealth.proposal import WRITABLE
from .registry import Tool, ToolContext


def check_section(p, store, text: str) -> list[dict]:
    from ..wealth.compliance import check_text
    from ..wealth.numbers import untraced_numbers
    problems = []
    for raw in untraced_numbers(text, p.fact_values):
        problems.append({"kind": "number", "rule_id": "R-W14", "text": raw,
                         "message": f"數字「{raw}」在工具結果裡找不到；請改成工具算出來的值或刪掉"})
    protected = any(store.product(i["product_id"]).get("principal_protected")
                    for i in (p.plans.get(p.recommended_plan_id) or {}).get("items", []))
    for f in check_text(text, store.policy, plan_has_principal_protected=protected):
        problems.append({"kind": "phrase", "rule_id": f.get("rule_id", "R-W13"), "text": f.get("evidence", {}).get("phrase", ""),
                         "message": f.get("message", "禁用語")})
    for cid in find_citations(text):
        if cid not in p.citations:
            problems.append({"kind": "citation", "rule_id": "", "text": cid,
                             "message": f"引用 {cid} 不是這份建議書搜過的段落；請先 search_bank_docs 再引用"})
    return problems


def apply_text(p, store, section_id: str, text: str, addresses: list[str], by: str) -> dict:
    problems = check_section(p, store, text)
    section = p.sections[section_id]
    section.check = {"ok": not problems, "problems": problems}
    if problems and by == "agent":
        return {"status": "rejected", "section_id": section_id, "problems": problems}
    section.text, section.addresses, section.updated_by = text, addresses, by
    p.edits_since_check = True
    return {"status": "saved" if not problems else "saved_with_problems", "section_id": section_id,
            "problems": problems}


def handler(args: dict, ctx: ToolContext) -> dict:
    store, _, _ = wb.client_info(ctx)
    p = wb.proposal(ctx)
    wb.require_editable(p)
    result = apply_text(p, store, args["section_id"], args["text"], args.get("addresses", []), "agent")
    result["_events"] = [wb.updated_event(p, [args["section_id"]])]
    return result


def summarize(r: dict) -> str:
    if r["status"] == "rejected":
        return f"{r['section_id']} 退回：" + "；".join(x["message"] for x in r["problems"][:2])
    return f"{r['section_id']} 已寫入"


TOOL = Tool(
    name="write_section",
    description="把一段文字寫進建議書。section_id：s1_profile 客戶概況、s2_health 健檢發現、s3_goal 目標解讀、s4_plans 建議哪個方案與理由、s5_products 為什麼選這些商品、s6_stress 用白話說明風險、s7_suitability 每個 WARN 的說明（addresses 填規則 ID）、s9_followup 追蹤計畫、client_summary 客戶版白話摘要、talking_points 理專面談重點。文字裡的數字必須來自工具結果；不能有禁用語；引用只能用搜過的段落 ID。沒過會退回並說明原因。",
    input_schema={"type": "object", "properties": {
        "section_id": {"type": "string", "enum": list(WRITABLE)},
        "text": {"type": "string"},
        "addresses": {"type": "array", "items": {"type": "string"}, "description": "這段說明了哪些 WARN，例如 [\"R-W07\"]"},
    }, "required": ["section_id", "text"]},
    requires_confirmation=False, handler=handler, summarize=summarize,
)
