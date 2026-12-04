"""流程 D：派發名單給理專（F-140）。主管已核准且法遵已核決（同意或修改後同意）才能派發；只有行銷主管能確認。
依名單裡每位客戶原本的理專分派，每位理專上限 max_leads_per_advisor（工程預設 40），超過的排到下一波；
派發後各理專多「行銷任務」。**不發送任何簡訊、LINE、Email**（鐵律 24）。"""
from __future__ import annotations

from ..auth.roles import MARKETING_APPROVE_ROLES
from ..bank.store import BankError
from . import marketing_workbench as mw
from .registry import Tool, ToolContext


def _gate(ctx: ToolContext):
    base, w = mw.campaign_of(ctx)
    problems = mw.dispatch_problems(w)
    if problems:
        raise BankError("不能派發：" + "；".join(problems))
    return base, w


def _advisor_names() -> dict[str, str]:
    return {a.get("advisor_id"): a.get("name", a.get("advisor_id")) for a in mw.ms_advisors()}


def describe_action(args: dict, ctx: ToolContext) -> dict:
    base, w = _gate(ctx)
    plan = mw.plan_dispatch(w)
    names = _advisor_names()
    per = "、".join(f"{names.get(a, a)} {len(rows)}" for a, rows in sorted(plan["per_advisor"].items()))
    total = sum(len(r) for r in plan["per_advisor"].values())
    return {"title": "派發名單給理專", "fields": [
        {"label": "活動", "value": f"{base['campaign_id']} {base.get('name', '')}"},
        {"label": "派發人數", "value": f"{total} 位"},
        {"label": "各理專", "value": per or "—"},
        {"label": "排到下一波", "value": f"{len(plan['queued'])} 位（每位理專上限 {plan['cap']}）"},
        {"label": "法遵", "value": mw.compliance_text(w)},
        {"label": "主管核准", "value": f"{w.approval.get('by', '')} {w.approval.get('at', '')}".strip()},
        {"label": "注意", "value": "系統不會發送任何簡訊、LINE、Email；由理專依名單聯繫"},
    ]}


def handler(args: dict, ctx: ToolContext) -> dict:
    if mw.actor_role(ctx) not in MARKETING_APPROVE_ROLES:
        raise BankError("派發名單需要「行銷主管」角色")
    base, w = _gate(ctx)
    from ..auth.deps import actor_of
    from ..wealth import audit
    name, uid = actor_of(getattr(ctx.session, "actor", None), "行銷主管")
    d = mw.create_tasks(w, base, mw.plan_dispatch(w), name)
    audit.append(name, "dispatch_leads", base["campaign_id"], {"task_count": d["task_count"],
                                                               "per_advisor": d["per_advisor"]}, actor_id=uid)
    return {"status": "dispatched", "task_count": d["task_count"], "per_advisor": d["per_advisor"],
            "queued": d["queued"], "cap": d["cap"]}


def summarize(r: dict) -> str:
    per = "、".join(f"{a} {n}" for a, n in sorted(r["per_advisor"].items()))
    return f"已派發 {r['task_count']} 位（{per}）"


TOOL = Tool(
    name="dispatch_leads",
    description="把最終名單派發給各理專成為「行銷任務」（會跳確認卡，只有行銷主管能按確認）。主管已核准、法遵已核決（同意或修改後同意）才能派發。不會發送任何訊息給客戶。只在使用者明確說要派發時呼叫。",
    input_schema={"type": "object", "properties": {}},
    requires_confirmation=True, handler=handler, describe_action=describe_action, summarize=summarize,
)
