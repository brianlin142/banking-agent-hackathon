"""流程 D 的 API（F-130、F-136～F-141，變更文件 16.7）。權限在後端檢查（鐵律 17）：
行銷 API 用 MARKETING_ROLES；核准企劃、派發名單的確認只給 MARKETING_APPROVE_ROLES；行銷任務給理專（自己的）與管理員。

主代理合併時要接（main.py、home.py 不在 D2 的範圍）：
- main.py：`app.include_router(marketing_router)`；`/api/reset` 呼叫 `api_marketing.reset()`；
  `POST /api/actions/{action_id}` 在 loop.resume 之前呼叫 `api_marketing.check_action_role(session, action_id, approve, user)`。
- home.py：海報 `opportunities`、`campaigns_running`、`plan_pending` 用 `home_posters(user)[key]`；
  理專「我的待辦」加 `advisor_todos(user)`。
- 流程 B 客戶清單的活動標籤：`campaign_tags(customer_ids, advisor_id)`（或前端直接讀 GET /api/marketing/tasks）。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from .auth.deps import api_error, ensure_workflow, require_roles, role_name
from .auth.roles import MARKETING_APPROVE_ROLES, MARKETING_ROLES
from .bank.store import BankError
from .tools import marketing_workbench as mw

router = APIRouter(prefix="/api/marketing")
MK = [Depends(require_roles(*MARKETING_ROLES))]
APPROVE_TOOLS = ("submit_plan_for_approval", "dispatch_leads")
DEFAULT_RUN_MESSAGE = "幫我產生 {cid} 的企劃"


def _sessions():
    from .main import sessions
    return sessions


def _err(exc: BankError, status: int = 404) -> HTTPException:
    return HTTPException(status, str(exc))


def _work(campaign_id: str) -> mw.Work:
    try:
        return mw.work(campaign_id)
    except BankError as exc:
        raise _err(exc)


def _campaign_session(request: Request, campaign_id: str):
    """一個活動一個 session（按鈕、問 AI、確認卡都用它）；重置後舊 session 不在就重建。"""
    w = _work(campaign_id)
    s = _sessions().get(w.session_id) if w.session_id else None
    if s is None or s.workflow_id != mw.WORKFLOW_ID:
        ensure_workflow(request, mw.WORKFLOW_ID)
        s = _sessions().create(campaign_id, mw.WORKFLOW_ID)
        w.session_id = s.session_id
    s.actor = getattr(request.state, "user", None)
    return s


def _stream(session, campaign_id: str, make):
    """NDJSON（同 /api/chat）：第一行 {"type":"session"}；整輪完成且文案都通過時補 campaign_progress 第 7 步。"""
    from . import main

    def events():
        yield {"type": "session", "session_id": session.session_id, "campaign_id": campaign_id}
        status = None
        for e in make():
            if e.get("type") == "done":
                status = e.get("status")
                w = mw.WORKS.get(campaign_id)
                if status == "completed" and w is not None and w.progress.get(6):
                    yield mw.mark_step(w, 7)
            yield e
    return main._stream(session, events)


def check_action_role(session, action_id: str, approve: bool = True, user: dict | None = None) -> None:
    """給 main.py 的 POST /api/actions/{action_id}：核准企劃、派發名單只有行銷主管（或管理員）能按確認 → 否則 403。"""
    if not approve or session is None:
        return
    action = session.pending_action(action_id)
    if action is None or action.tool not in APPROVE_TOOLS:
        return
    role = (user or getattr(session, "actor", None) or {}).get("role", "")
    if role not in MARKETING_APPROVE_ROLES:
        what = "核准企劃" if action.tool == "submit_plan_for_approval" else "派發名單"
        raise api_error(403, "forbidden", f"{what}需要「{role_name('marketing_head')}」角色。")


def reset() -> None:
    mw.reset()


# ---------------------------------------------------------------- 活動
@router.get("/campaigns", dependencies=MK)
def campaigns() -> list[dict]:
    return [mw.summary_row(c) for c in mw.ms_campaigns()]


class CampaignIn(BaseModel):
    name: str
    product_id: str = ""
    objective: str = ""
    budget: int | None = None
    period_start: str = ""
    period_end: str = ""
    channels: list[str] | None = None
    opportunity_id: str | None = None
    segment_conditions: list[dict] | None = None


@router.post("/campaigns", dependencies=MK)
def create_campaign(body: CampaignIn, request: Request) -> dict:
    if not body.name.strip():
        raise HTTPException(400, "活動名稱不能是空的")
    data = {k: v for k, v in body.model_dump().items() if v not in (None, "")}
    if body.opportunity_id and not body.segment_conditions:  # 用商機卡建立：帶入商機的條件
        op = next((o for o in mw.ms_opportunities() if o.get("opportunity_id") == body.opportunity_id), None)
        if op and op.get("conditions"):
            data["segment_conditions"] = op["conditions"]
    user = getattr(request.state, "user", None) or {}
    data.setdefault("owner", user.get("name", ""))
    data["status"] = "planning"
    c = mw.ms_create_campaign(data)
    return mw.campaign_public(c["campaign_id"])


@router.get("/campaigns/{campaign_id}", dependencies=MK)
def campaign(campaign_id: str) -> dict:
    try:
        return mw.campaign_public(campaign_id)
    except BankError as exc:
        raise _err(exc)


class RunIn(BaseModel):
    message: str | None = None


@router.post("/campaigns/{campaign_id}/run", dependencies=MK)
def run(campaign_id: str, request: Request, body: RunIn | None = None):
    """按鈕（AI 產生企劃／送法遵檢核／送主管核准／派發名單）都走這裡：message 不給＝產生企劃。"""
    from . import main
    from .agent import loop
    session = _campaign_session(request, campaign_id)
    message = ((body.message if body else None) or DEFAULT_RUN_MESSAGE.format(cid=campaign_id)).strip()
    return _stream(session, campaign_id, lambda: loop.run_turn(main.store, session, message))


class ActionIn(BaseModel):
    approve: bool
    edits: dict | None = None


@router.post("/campaigns/{campaign_id}/actions/{action_id}", dependencies=MK)
def decide(campaign_id: str, action_id: str, body: ActionIn, request: Request):
    """確認卡（同 /api/actions，不用帶 session_id）：核准企劃、派發名單只有行銷主管能確認（T-HN-102）。"""
    from . import main
    from .agent import loop
    w = _work(campaign_id)
    session = _sessions().get(w.session_id) if w.session_id else None
    if session is None or session.pending_action(action_id) is None:
        raise HTTPException(404, "這個動作已經處理過或不存在")
    user = getattr(request.state, "user", None)
    check_action_role(session, action_id, body.approve, user)
    session.actor = user
    return _stream(session, campaign_id, lambda: loop.resume(main.store, session, action_id, body.approve, body.edits))


def _locked(w: mw.Work, session) -> None:
    if w.dispatch.get("status") == "dispatched":
        raise HTTPException(409, "名單已派發，活動已鎖定")
    if session is not None and session.lock.locked():
        raise HTTPException(409, "Agent 正在處理這個活動，請稍後再改")


class SegmentIn(BaseModel):
    conditions: list[dict]


@router.patch("/campaigns/{campaign_id}/segment", dependencies=MK)
def patch_segment(campaign_id: str, body: SegmentIn) -> dict:
    """改條件 → 程式重算客群、漏斗、預估（F-133～F-135）。"""
    base, w = mw.ms_campaign(campaign_id), _work(campaign_id)
    _locked(w, _sessions().get(w.session_id) if w.session_id else None)
    try:
        mw.apply_segment(w, base, body.conditions)
        mw.apply_screen(w, base)
        mw.apply_estimate(w, base)
    except BankError as exc:
        raise HTTPException(400, str(exc))
    return {"segment": mw.segment_view(w), "screen": mw.screen_view(w), "estimate": w.estimate,
            "campaign": mw.campaign_public(campaign_id)}


class CopyIn(BaseModel):
    text: str


@router.patch("/campaigns/{campaign_id}/copies/{channel}", dependencies=MK)
def patch_copy(campaign_id: str, channel: str, body: CopyIn, request: Request) -> dict:
    """行銷人員改文案 → 重新預檢（有 BLOCK 也存，畫面顯示結果；送法遵時會擋）。"""
    from .auth.deps import request_actor
    from .wealth import audit
    base, w = mw.ms_campaign(campaign_id), _work(campaign_id)
    _locked(w, _sessions().get(w.session_id) if w.session_id else None)
    if channel not in mw.CHANNELS:
        raise HTTPException(404, f"沒有這個通路：{channel}")
    if not body.text.strip():
        raise HTTPException(400, "文案不能是空的")
    if w.compliance.get("case_id") and not w.compliance.get("conclusion"):
        raise HTTPException(409, "文案已送法遵審查中，不能改")
    copy = mw.save_copy(w, channel, body.text.strip(), "user", mw.product_id_of(base))
    name, uid = request_actor(request, "行銷企劃")
    audit.append(name, "edit_copy", campaign_id, {"channel": channel, "ok": copy["check"]["ok"]}, actor_id=uid)
    return {"copy": copy, "campaign": mw.campaign_public(campaign_id)}


class AddBackIn(BaseModel):
    reason: str = ""


@router.post("/campaigns/{campaign_id}/audience/{customer_id}", dependencies=MK)
def add_back(campaign_id: str, customer_id: str, body: AddBackIn, request: Request) -> dict:
    """手動加回（鐵律 23）：R-MK01～03 剔除的不能加回（409）；其他要寫理由（400）；加回後程式重跑篩選。"""
    from .auth.deps import request_actor
    from .wealth import audit
    base, w = mw.ms_campaign(campaign_id), _work(campaign_id)
    _locked(w, _sessions().get(w.session_id) if w.session_id else None)
    ex = next((e for e in (w.screen or {}).get("excluded") or [] if e.get("customer_id") == customer_id), None)
    if ex is None:
        raise HTTPException(404, f"{customer_id} 不在這個活動的排除清單")
    if ex.get("rule_id") in ("R-MK01", "R-MK02", "R-MK03") or ex.get("overridable") is False:
        raise HTTPException(409, f"{ex.get('rule_id')}（{ex.get('reason', '')}）剔除的客戶不能手動加回")
    if not body.reason.strip():
        raise HTTPException(400, "手動加回一定要寫理由")
    w.manual_adds[customer_id] = body.reason.strip()
    mw.apply_screen(w, base)
    if w.estimate:
        mw.apply_estimate(w, base)
    name, uid = request_actor(request, "行銷企劃")
    audit.append(name, "add_back", campaign_id, {"customer_id": customer_id, "rule_id": ex.get("rule_id"),
                                                 "reason": body.reason.strip()}, actor_id=uid)
    return {"screen": mw.screen_view(w), "estimate": w.estimate, "campaign": mw.campaign_public(campaign_id)}


@router.get("/opportunities", dependencies=MK)
def opportunities() -> list[dict]:
    return mw.ms_opportunities()


# ---------------------------------------------------------------- 理專的行銷任務（F-141）
def _task_user(request: Request) -> dict:
    user = getattr(request.state, "user", None) or {}
    if user.get("role") not in ("advisor", "admin"):
        raise api_error(403, "forbidden", "行銷任務只給「理專」（自己的）與管理員。")
    return user


@router.get("/tasks")
def tasks(request: Request, campaign_id: str | None = None) -> list[dict]:
    user = _task_user(request)
    adv = user.get("user_id") if user.get("role") == "advisor" else None
    return mw.tasks_for(adv, campaign_id)


class TaskIn(BaseModel):
    status: str                 # contacted／interested／declined
    opt_out: bool = False       # 客戶表示拒絕行銷（寫回客戶資料，之後所有活動 R-MK01 剔除）
    note: str = ""


@router.patch("/tasks/{task_id}")
def patch_task(task_id: str, body: TaskIn, request: Request) -> dict:
    from .auth.deps import request_actor
    from .wealth import audit
    user = _task_user(request)
    t = next((x for x in mw.TASKS if x["task_id"] == task_id), None)
    if t is None:
        raise HTTPException(404, f"沒有這個任務：{task_id}")
    if user.get("role") == "advisor" and t["advisor_id"] != user.get("user_id"):
        raise api_error(403, "forbidden", "只能標記自己的行銷任務。")
    if body.status not in mw.TASK_STATUS:
        raise HTTPException(400, f"status 只能是 {'、'.join(mw.TASK_STATUS)}")
    t.update({"status": body.status, "status_label": mw.TASK_STATUS[body.status], "note": body.note.strip(),
              "updated_at": audit.now_text()})
    if body.opt_out:
        t["opt_out"] = True
        mw.ms_set_opt_out(t["customer_id"])
    name, uid = request_actor(request, "理專")
    audit.append(name, "mark_task", t["campaign_id"], {"task_id": task_id, "status": body.status,
                                                       "opt_out": body.opt_out}, actor_id=uid)
    return t


# ---------------------------------------------------------------- 給 home.py 與流程 B（主代理接）
def campaign_tags(customer_ids=None, advisor_id: str | None = None) -> dict[str, list[dict]]:
    return mw.campaign_tags(list(customer_ids) if customer_ids is not None else None, advisor_id)


def advisor_todos(user: dict) -> list[dict]:
    """理專首頁「我的待辦」：行銷任務：N 位客戶待聯繫（每個活動一筆）。"""
    if user.get("role") not in ("advisor", "admin"):
        return []
    adv = user.get("user_id") if user.get("role") == "advisor" else None
    by: dict[str, dict] = {}
    for t in mw.tasks_for(adv):
        if t["status"] != "pending":
            continue
        d = by.setdefault(t["campaign_id"], {"n": 0, "tag": t["tag"], "name": t["campaign_name"]})
        d["n"] += 1
    return [{"title": f"行銷任務：{d['n']} 位客戶待聯繫", "sub": f"{cid} {d['name']}・{d['tag']}",
             "link": f"#/wealth?campaign={cid}"} for cid, d in by.items()]


def home_posters(user: dict) -> dict[str, dict]:
    """首頁海報（鐵律 19：只用程式算、不呼叫模型；出錯回空 dict，home.py 用替代海報）。
    回 {"opportunities": 海報, "campaigns_running": 海報, "plan_pending": 海報}，形狀同 home._poster。"""
    from .home import _bar, _module_link, _poster
    role = user.get("role", "")
    as_of = mw.ms_as_of()
    out: dict[str, dict] = {}
    try:
        ops = sorted(mw.ms_opportunities(), key=lambda o: -int(o.get("count") or 0))
        bars = [_bar(str(o.get("title", ""))[:10], int(o.get("count") or 0), f"{int(o.get('count') or 0)} 位") for o in ops[:4]]
        if ops:
            top = ops[0]
            out["opportunities"] = _poster("opportunities", "AI 建議商機", str(top.get("title", "")), str(top.get("why", "")),
                                           as_of, int(top.get("count") or 0), "位", "最大的商機", bars,
                                           _module_link(role, "marketing", opportunity=str(top.get("opportunity_id", ""))))
        else:
            out["opportunities"] = _poster("opportunities", "AI 建議商機", "目前沒有商機", "", as_of, 0, "位", "", [],
                                           _module_link(role, "marketing"))
    except Exception:
        pass
    try:
        rows = [mw.summary_row(c) for c in mw.ms_campaigns()]
        running = [r for r in rows if r["status"] not in ("closed",)]
        dispatched = [r for r in rows if r["status"] == "dispatched"]
        bars = [_bar(label, sum(1 for r in rows if r["status"] == k), f"{sum(1 for r in rows if r['status'] == k)} 檔")
                for k, label in mw.STATUS_LABEL.items() if k != "closed"]
        prog = [mw.task_progress(r["campaign_id"]) for r in dispatched]
        total = sum(p["total"] for p in prog)
        done = total - sum(p["pending"] for p in prog)
        desc = f"已派發 {len(dispatched)} 檔，理專已聯繫 {done}／{total} 位。" if dispatched else "還沒有派發的活動。"
        out["campaigns_running"] = _poster("campaigns_running", "進行中活動", f"{len(running)} 檔活動進行中", desc, as_of,
                                           len(running), "檔", "進行中的活動", bars, _module_link(role, "marketing"))
        pend = [r for r in rows if r["status"] in ("pending_compliance", "pending_approval") and r["approval_status"] != "approved"]
        title = f"{pend[0]['campaign_id']} {pend[0]['name']}等你核准" if pend else "目前沒有待核准的企劃"
        out["plan_pending"] = _poster("plan_pending", "待核准", title,
                                      f"法遵：{pend[0]['compliance']}，名單 {pend[0]['audience_count'] or 0} 位。" if pend else "",
                                      as_of, len(pend), "檔", "待主管核准的企劃",
                                      [_bar("待核准", len(pend), f"{len(pend)} 檔")],
                                      _module_link(role, "marketing", campaign=pend[0]["campaign_id"] if pend else ""))
    except Exception:
        pass
    return out
