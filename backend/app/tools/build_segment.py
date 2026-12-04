"""流程 D：客群建立（F-133）。Agent 只能給結構化條件，人數與輪廓由程式算（鐵律 23：Agent 不能直接挑人）。"""
from __future__ import annotations

from ..bank.store import BankError
from . import marketing_workbench as mw
from .registry import Tool, ToolContext


def handler(args: dict, ctx: ToolContext) -> dict:
    base, w = mw.campaign_of(ctx)
    mw.require_editable(w)
    conditions = args.get("conditions")
    if not isinstance(conditions, list) or not conditions:
        raise BankError("conditions 要是至少一個條件的清單，例如 [{\"field\": \"age\", \"op\": \"between\", \"value\": [35, 64]}]")
    mw.apply_segment(w, base, conditions)
    w.screen, w.estimate = None, None   # 條件變了：舊的名單與預估作廢
    view = mw.segment_view(w)
    return {**view, "_events": [{"type": "segment_updated", "campaign_id": w.campaign_id, "segment": view},
                                mw.mark_step(w, 2)]}


def summarize(r: dict) -> str:
    return f"符合條件 {r.get('count')} 位"


TOOL = Tool(
    name="build_segment",
    description="用結構化條件描述目標客群，程式檢查欄位與運算子並算出人數與輪廓（年齡、資產、風險屬性分布）。你不能直接選人或指定客戶。條件格式：[{\"field\": 欄位, \"op\": 運算子, \"value\": 值}]；常用欄位 age（年齡）、segment（示範客群 SG01～SG12）、aum（資產）、cash_ratio（現金比例 0～1）、td_maturity_month（定存到期月 YYYY-MM）、risk_profile（風險屬性）；運算子 ==、!=、>、>=、<、<=、between（value 給 [下限, 上限]）、in（value 給清單）。不合法會退回。",
    input_schema={"type": "object", "properties": {
        "conditions": {"type": "array", "items": {"type": "object", "properties": {
            "field": {"type": "string"}, "op": {"type": "string"}, "value": {}}, "required": ["field", "op", "value"]}},
    }, "required": ["conditions"]},
    requires_confirmation=False, handler=handler, summarize=summarize,
)
