"""流程 E：資產觀點表（F-167）。Agent 對 6 類資產給 加碼／中立／減碼、理由、證據 ID；程式跟上月比較。
證據 ID 不存在 → 整批拒絕（T-HN-111）；跟上月不同但理由空白或證據 < 2 → 寫入並提醒，check_research 的 R-RS06 會擋。
不帶 views 呼叫：只回上月與目前的觀點表（不改）。"""
from __future__ import annotations

from . import research_workbench as rw
from .registry import Tool, ToolContext


def handler(args: dict, ctx: ToolContext) -> dict:
    r = rw.report_of(ctx)
    r.require_editable()
    views = args.get("views") or []
    if not views:
        res = {"status": "read_only", "prev_report_id": r.prev_view.get("report_id"), "house_view": r.house_view_rows(),
               "asset_classes": list(r.house_view)}
        out = dict(res)
        out["_events"] = [e for e in [r.mark_progress("propose_house_view")] if e]
        return out
    res = rw.apply_house_view(r, views, "agent")
    if res["warnings"]:
        res["next"] = "有觀點變更缺理由或證據不足 2 個（R-RS06）：補證據（用 get_news／get_macro 的 ID）或改回上月觀點。"
    r.results["propose_house_view"] = {"house_view": res["house_view"]}
    out = dict(res)
    out["_events"] = [e for e in [r.mark_progress("propose_house_view")] if e] + [rw.house_view_event(r), rw.section_event(r, ["rs5_views"])]
    return out


def summarize(res: dict) -> str:
    if res.get("status") == "read_only":
        return "讀取上月觀點表"
    changed = [x for x in res["house_view"] if x["changed"]]
    s = "、".join(f"{x['asset_class']} {x['prev']}→{x['view']}" for x in changed) or "全部沿用上月"
    return s + (f"；{len(res['warnings'])} 項證據不足" if res.get("warnings") else "")


TOOL = Tool(
    name="propose_house_view",
    description="【流程 E 投研】提出資產觀點表：6 類資產（台股、美股、新興股、投資等級債、非投資等級債、美元）各給 加碼／中立／減碼、理由、證據 ID（evidence_ids，只能用工具給的 N-、MC-、D-、MV-、CH- ID）。"
                "跟上月不同的一定要有理由與至少 2 個證據（R-RS06）。沒給的資產類別沿用上月。不帶 views 呼叫可以先看上月觀點表。",
    input_schema={"type": "object", "properties": {"views": {"type": "array", "items": {"type": "object", "properties": {
        "asset_class": {"type": "string"}, "view": {"type": "string", "enum": ["加碼", "中立", "減碼", "overweight", "neutral", "underweight"]},
        "reason": {"type": "string"}, "evidence_ids": {"type": "array", "items": {"type": "string"}}},
        "required": ["asset_class", "view"]}}}},
    requires_confirmation=False, handler=handler, summarize=summarize,
)
