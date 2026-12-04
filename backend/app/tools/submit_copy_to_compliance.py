"""流程 D：文案送法遵檢核（F-138）。打包四個通路的文案（每個通路一頁）建立流程 C 的 C1 案件
（source_workflow=marketing_campaign、送審單位行銷企劃部）。

確認卡：變更文件 12 節的工具表沒標，但 15 節 T-HN-105 寫「送法遵、主管核准、派發三張確認卡」，而且送審屬於
「送出申請」（registry 的規定）→ 要確認卡；行銷企劃或行銷主管都能確認。
mock 模式（示範）：C 回「修改後同意」並附一處修訂（變更文件 13 節；只記在 D 這邊，C 的案件照常是審查中，
C 真的核決後以 C 的結論為準）。
"""
from __future__ import annotations

from ..auth.roles import MARKETING_ROLES
from ..bank.store import BankError
from . import marketing_workbench as mw
from .registry import Tool, ToolContext


def _gate(ctx: ToolContext):
    base, w = mw.campaign_of(ctx)
    mw.require_editable(w)
    mw.sync_compliance(w)
    if w.compliance.get("case_id") and w.compliance.get("conclusion") != "reject":
        raise BankError(f"文案已經送過法遵（{mw.compliance_text(w)}）")
    channels = mw.channels_of(base)
    missing = [mw.CHANNEL_LABEL[ch] for ch in channels if ch not in w.copies]
    if missing:
        raise BankError("還有通路沒有文案：" + "、".join(missing))
    blocked = [mw.CHANNEL_LABEL[ch] for ch in channels if w.copies[ch]["status"] != "ok"]
    if blocked:
        raise BankError("這些文案預檢還有 BLOCK，要先改好：" + "、".join(blocked))
    return base, w, channels


def describe_action(args: dict, ctx: ToolContext) -> dict:
    base, w, channels = _gate(ctx)
    warns = sum(w.copies[ch]["check"]["warn_count"] for ch in channels)
    return {"title": "送法遵檢核", "fields": [
        {"label": "活動", "value": f"{base['campaign_id']} {base.get('name', '')}"},
        {"label": "文案", "value": "、".join(f"{mw.CHANNEL_LABEL[ch]} 第 {w.copies[ch]['version']} 版" for ch in channels)},
        {"label": "預檢", "value": f"BLOCK 0、WARN {warns}"},
        {"label": "送審單位", "value": "行銷企劃部"},
        {"label": "送出後", "value": "流程 C 建立法遵案件；法遵核決前文案鎖定，不能派發"},
    ]}


def handler(args: dict, ctx: ToolContext) -> dict:
    if mw.actor_role(ctx) not in MARKETING_ROLES:
        raise BankError("送法遵檢核需要「行銷企劃」或「行銷主管」角色")
    base, w, channels = _gate(ctx)
    from ..auth.deps import actor_of
    from ..wealth import audit
    name, uid = actor_of(getattr(ctx.session, "actor", None), base.get("owner") or "行銷企劃")
    title = f"行銷活動 {base['campaign_id']} {base.get('name', '')} 文案"
    case = mw.c_create_case(title, mw.pack_pages(w, channels))
    w.compliance = {"case_id": case["case_id"], "status": "submitted", "submitted_at": audit.now_text(),
                    "submitted_by": name, "mock_c": case["mock"], "applied_version": 1,
                    "channels": channels, "versions": {ch: w.copies[ch]["version"] for ch in channels}}
    w.status = "pending_compliance"
    if mw.is_mock_mode():
        mw.simulate_conditional(w)
        w.status = "pending_approval"
    audit.append(name, "submit_compliance", base["campaign_id"], {"case_id": case["case_id"]}, actor_id=uid)
    events = [mw.copy_event(w, ch) for ch in w.compliance.get("revised_channels", [])]
    return {"status": "submitted", "case_id": case["case_id"], "compliance": mw.compliance_text(w),
            "conclusion": w.compliance.get("conclusion"), "revisions": w.compliance.get("revisions", []),
            "_events": events}


def summarize(r: dict) -> str:
    return f"已送法遵：{r['case_id']}，{r['compliance']}"


TOOL = Tool(
    name="submit_copy_to_compliance",
    description="把這個活動所有通路的文案打包送法遵檢核（流程 C 建立案件，會跳確認卡）。所有文案預檢都沒有 BLOCK 才能送。只在使用者明確說要送法遵時呼叫。",
    input_schema={"type": "object", "properties": {"note": {"type": "string", "description": "給法遵的備註"}}},
    requires_confirmation=True, handler=handler, describe_action=describe_action, summarize=summarize,
)
