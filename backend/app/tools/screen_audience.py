"""流程 D：名單篩選與漏斗（F-134，純程式；R-MK01～R-MK06、R-MK09 在 D1 的 marketing/screening.py）。

回給模型的只有漏斗摘要（每層剔掉幾人、規則 ID、各理專人數），不給整份名單：Agent 不能挑人或要求加回（鐵律 23）。
完整名單與排除清單放在 funnel_updated 事件與 GET /api/marketing/campaigns/{id}。
"""
from __future__ import annotations

from . import marketing_workbench as mw
from .registry import Tool, ToolContext


def handler(args: dict, ctx: ToolContext) -> dict:
    base, w = mw.campaign_of(ctx)
    mw.require_editable(w)
    screen = mw.apply_screen(w, base)
    summary = mw.funnel_summary(screen)
    return {**summary, "_events": [{"type": "funnel_updated", "campaign_id": w.campaign_id, "screen": mw.screen_view(w)},
                                   mw.mark_step(w, 3)]}


def summarize(r: dict) -> str:
    steps = "、".join(f"{f.get('rule_id')} −{f.get('removed')}" for f in (r.get("funnel") or []))
    return f"符合 {r.get('start')} → 最終名單 {r.get('final_count')} 位（{steps}）"


TOOL = Tool(
    name="screen_audience",
    description="依名單規則（R-MK01 拒絕行銷、R-MK02 風險屬性不適合、R-MK03 KYC 過期、R-MK04 高齡限面談、R-MK05 近 30 天行銷太頻繁、R-MK06 未同意行銷限理專聯繫、R-MK09 理專名單上限）逐層剔除目前客群，回傳漏斗與最終人數。純程式，不經模型；被剔除的人你不能加回。",
    input_schema={"type": "object", "properties": {}},
    requires_confirmation=False, handler=handler, summarize=summarize,
)
