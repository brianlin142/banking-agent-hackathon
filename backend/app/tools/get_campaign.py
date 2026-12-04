"""流程 D：讀活動目標、商品與目前狀態（F-130，變更文件 16.7）。"""
from __future__ import annotations

from . import marketing_workbench as mw
from .registry import Tool, ToolContext


def handler(args: dict, ctx: ToolContext) -> dict:
    base, w = mw.campaign_of(ctx)
    sync = mw.sync_compliance(w)
    start, end = mw.period_of(base)
    product = mw.wealth_product(mw.product_id_of(base))
    pol = mw.ms_policy()
    status = mw.status_of(base, w)
    result = {
        "campaign_id": base["campaign_id"], "name": base.get("name", ""), "objective": base.get("objective", ""),
        "status": status, "status_label": mw.STATUS_LABEL.get(status, ""),
        "budget": base.get("budget"), "period_start": start, "period_end": end, "channels": mw.channels_of(base),
        "opportunity_id": base.get("opportunity_id"), "segment_conditions": base.get("segment_conditions") or [],
        "product": {"product_id": product.get("product_id"), "name": product.get("name"), "rr": product.get("rr"),
                    "currency": product.get("currency"),
                    "may_pay_from_capital": (product.get("distribution") or {}).get("may_pay_from_capital"),
                    "doc_id": product.get("doc_id")} if product else None,
        "policy": {"sms_max_chars": pol.get("sms_max_chars"), "max_leads_per_advisor": pol.get("max_leads_per_advisor"),
                   "contact_days": pol.get("contact_days"), "opt_out_text": pol.get("opt_out_text")},
        "as_of": mw.ms_as_of(),
        "segment": mw.segment_view(w), "funnel": mw.funnel_summary(w.screen), "estimate": w.estimate,
        "copies": {ch: {"status": c["status"], "version": c["version"]} for ch, c in w.copies.items()},
        "compliance": mw.compliance_text(w), "approval": w.approval.get("status", "none"),
        "dispatch": w.dispatch.get("status", "none"),
    }
    if sync.get("conclusion"):
        result["compliance_conclusion"] = sync.get("conclusion")
    w.add_facts("get_campaign", result)
    result["_events"] = [mw.mark_step(w, 1)]
    return result


def summarize(r: dict) -> str:
    p = r.get("product") or {}
    return f"{r['campaign_id']} {r['name']}（{r['status_label']}）・商品 {p.get('name') or '未指定'}"


TOOL = Tool(
    name="get_campaign",
    description="讀這個行銷活動的目標、商品（含風險等級 RR）、預算、期間、通路與目前狀態（客群、漏斗、預估、文案、法遵、主管核准、派發）。每次開始先呼叫。",
    input_schema={"type": "object", "properties": {}},
    requires_confirmation=False, handler=handler, summarize=summarize,
)
