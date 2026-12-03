"""流程 B：目標試算（F-22）。確定性公式（終值／年金），假設報酬標在結果裡。"""
from __future__ import annotations

from ..wealth import workbench as wb
from .registry import Tool, ToolContext

FIELDS = ("goal_type", "target_amount", "years", "current_amount", "monthly_contribution", "assumed_return",
          "monthly_withdrawal")


def handler(args: dict, ctx: ToolContext) -> dict:
    from ..wealth.planning import plan_goal
    wb.client_info(ctx)
    result = plan_goal(**{k: args[k] for k in FIELDS if k in args})
    return wb.record(ctx, "plan_goal", result, section_data={"s3_goal": result})


TOOL = Tool(
    name="plan_goal",
    description="目標試算：給目標金額、年限、現有資金、每月投入、假設年報酬，算缺口、需要的每月投入、需要的年報酬；退休提領型（retirement_income）給每月提領金額，算可以撐幾年。",
    input_schema={"type": "object", "properties": {
        "goal_type": {"type": "string", "enum": ["retirement_income", "education", "growth", "regular_saving"]},
        "target_amount": {"type": "number", "description": "目標金額（新臺幣）"},
        "years": {"type": "number", "description": "年限"},
        "current_amount": {"type": "number", "description": "現有可投入資金"},
        "monthly_contribution": {"type": "number"},
        "assumed_return": {"type": "number", "description": "假設年報酬，小數（0.04 = 4%）"},
        "monthly_withdrawal": {"type": "number", "description": "退休每月提領金額"},
    }, "required": ["goal_type", "years", "assumed_return"]},
    requires_confirmation=False, handler=handler,
)
