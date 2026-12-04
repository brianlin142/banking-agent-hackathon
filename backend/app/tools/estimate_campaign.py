"""流程 D：成效預估（F-135，純程式；算法在 D1 的 marketing/estimate.py：歷史回應率 × 人數）。"""
from __future__ import annotations

from . import marketing_workbench as mw
from .registry import Tool, ToolContext


def handler(args: dict, ctx: ToolContext) -> dict:
    base, w = mw.campaign_of(ctx)
    mw.require_editable(w)
    est = mw.apply_estimate(w, base)
    return {**est, "_events": [{"type": "estimate_updated", "campaign_id": w.campaign_id, "estimate": est},
                               mw.mark_step(w, 4)]}


def summarize(r: dict) -> str:
    return (f"預估觸及 {r.get('reach')}、回應 {r.get('responses')}、轉換 {r.get('conversions')}"
            + ("（樣本少，參考用）" if r.get("low_sample") else ""))


TOOL = Tool(
    name="estimate_campaign",
    description="依過去活動在各客群、各通路的回應率與轉換率，算出最終名單的預估觸及、回應、轉換、新增資產、成本與投報，每個數字附算法；歷史樣本不足時標「樣本少，參考用」。純程式，不經模型。",
    input_schema={"type": "object", "properties": {}},
    requires_confirmation=False, handler=handler, summarize=summarize,
)
