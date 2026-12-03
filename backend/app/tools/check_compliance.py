"""流程 B：合規檢查（F-23、F-25）。規則是純程式（app.wealth.compliance），不經模型（架構鐵律 9）。
每次結果只增不改地存進建議書的 compliance_history，並送 compliance_result 事件給前端。"""
from __future__ import annotations

import datetime as dt

from ..bank.store import BankError
from ..wealth import workbench as wb
from .registry import Tool, ToolContext


def run_check(p, store, client: dict, age: int, plan_id: str) -> dict:
    from ..wealth.compliance import check_compliance
    if plan_id not in p.plan_inputs:
        raise BankError(f"沒有這個方案：{plan_id}")
    p.recommended_plan_id = plan_id
    result = check_compliance(p.compliance_input(store, client, age, plan_id), store)
    result.setdefault("plan_id", plan_id)
    result.setdefault("checked_at", dt.datetime.now().isoformat(timespec="seconds"))
    result["round"] = len(p.compliance_history) + 1
    p.compliance_history.append(result)
    p.edits_since_check = False
    if result.get("block_count"):
        p.revision_round += 1
    return result


def handler(args: dict, ctx: ToolContext) -> dict:
    store, client, age = wb.client_info(ctx)
    p = wb.proposal(ctx)
    wb.require_editable(p)
    result = run_check(p, store, client, age, args.get("plan_id") or p.recommended_plan_id)
    max_rounds = store.policy.get("max_revision_rounds", 3)
    out = dict(result)
    out["revision_round"] = p.revision_round
    out["max_revision_rounds"] = max_rounds
    out["unaddressed_warns"] = p.unaddressed_warns()
    if result.get("block_count") and p.revision_round >= max_rounds:
        out["next"] = "已修正 3 輪仍有 BLOCK：停止修改，把剩下的問題與建議做法交給理專決定。"
    elif result.get("block_count"):
        out["next"] = "有 BLOCK：修改方案（build_allocation）或文字（write_section）後再檢查。"
    elif out["unaddressed_warns"]:
        out["next"] = "沒有 BLOCK；請在 s7_suitability 說明這些 WARN（addresses）後再檢查一次。"
    else:
        out["next"] = "沒有 BLOCK，WARN 都已說明：可以請理專審閱後送出覆核。"
    out["_events"] = [{"type": "compliance_result", "proposal_id": p.proposal_id, "result": result},
                      wb.updated_event(p, ["s7_suitability"])]
    return out


def summarize(r: dict) -> str:
    return f"第 {r['round']} 次檢查（{r['plan_id']}）：BLOCK {r.get('block_count', 0)}、WARN {r.get('warn_count', 0)}"


TOOL = Tool(
    name="check_compliance",
    description="對建議方案與整份建議書做合規檢查（R-W01～R-W15，純程式規則，結果不能修改）。回傳每條規則的結果（BLOCK／WARN／INFO、訊息、證據、依據）。有 BLOCK 就要修正再檢查，最多 3 輪。",
    input_schema={"type": "object", "properties": {"plan_id": {"type": "string", "description": "沒填 = 建議方案"}}},
    requires_confirmation=False, handler=handler, summarize=summarize,
)
