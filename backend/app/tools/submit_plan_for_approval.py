"""流程 D：企劃送主管核准（F-139）。確認卡只有行銷主管（或管理員）能按確認（handler 檢查登入角色；
API POST /api/marketing/campaigns/{id}/actions/{action_id} 另外先回 403）。"""
from __future__ import annotations

from ..auth.roles import MARKETING_APPROVE_ROLES
from ..bank.store import BankError
from . import marketing_workbench as mw
from .registry import Tool, ToolContext


def _gate(ctx: ToolContext):
    base, w = mw.campaign_of(ctx)
    mw.require_editable(w)
    problems = []
    if not w.screen:
        problems.append("還沒有最終名單")
    if not w.estimate:
        problems.append("還沒有成效預估")
    if not all((w.copies.get(ch) or {}).get("status") == "ok" for ch in mw.channels_of(base)):
        problems.append("文案還沒全部通過預檢")
    if not w.compliance.get("case_id"):
        problems.append("文案還沒送法遵檢核")
    if w.approval.get("status") == "approved":
        problems.append("主管已經核准過")
    if problems:
        raise BankError("不能送主管核准：" + "；".join(problems))
    return base, w


def describe_action(args: dict, ctx: ToolContext) -> dict:
    base, w = _gate(ctx)
    est = w.estimate or {}
    roi = est.get("roi")
    return {"title": "送行銷主管核准企劃", "fields": [
        {"label": "活動", "value": f"{base['campaign_id']} {base.get('name', '')}"},
        {"label": "名單人數", "value": f"{(w.screen or {}).get('final_count', 0):,} 位"},
        {"label": "預算", "value": f"NT${int(base.get('budget') or 0):,}"},
        {"label": "預估成本", "value": f"NT${int(est.get('cost') or 0):,}"},
        {"label": "預估回應／轉換", "value": f"{est.get('responses', '—')} 位／{est.get('conversions', '—')} 位"},
        {"label": "預估投報", "value": "—" if roi is None else str(roi)},
        {"label": "法遵狀態", "value": mw.compliance_text(w)},
        {"label": "誰確認", "value": "只有行銷主管能按確認"},
    ]}


def handler(args: dict, ctx: ToolContext) -> dict:
    if mw.actor_role(ctx) not in MARKETING_APPROVE_ROLES:
        raise BankError("核准企劃需要「行銷主管」角色")
    base, w = _gate(ctx)
    from ..auth.deps import actor_of
    from ..wealth import audit
    name, uid = actor_of(getattr(ctx.session, "actor", None), "行銷主管")
    w.approval = {"status": "approved", "by": name, "at": audit.now_text(), "note": args.get("note", "")}
    w.status = "pending_approval"
    audit.append(name, "approve_plan", base["campaign_id"], {"final_count": (w.screen or {}).get("final_count")},
                 actor_id=uid)
    return {"status": "approved", "approved_by": name, "compliance": mw.compliance_text(w)}


def summarize(r: dict) -> str:
    return f"行銷主管 {r['approved_by']} 已核准企劃"


TOOL = Tool(
    name="submit_plan_for_approval",
    description="把企劃送行銷主管核准（會跳確認卡，只有行銷主管能按確認）。要有名單、預估、文案全部通過預檢且已送法遵。只在使用者明確說要送主管核准時呼叫。",
    input_schema={"type": "object", "properties": {"note": {"type": "string", "description": "給主管的備註"}}},
    requires_confirmation=True, handler=handler, describe_action=describe_action, summarize=summarize,
)
