"""流程 D 行銷企劃：Agent、工具、API、劇本（T-HN-092、T-HN-099～105）。

D1（backend/app/marketing/）還沒合併時，用 tests/fixtures/marketing_stub/ 的替身掛成 app.marketing；
主代理還沒接 main.py／workflows／mock_provider 時，`wired` fixture 先在測試裡接上（接過就什麼都不做）。
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

from conftest import events_of, login_as

FIXTURES = Path(__file__).parent / "fixtures" / "marketing_stub" / "marketing"
REPO = Path(__file__).resolve().parents[2]


def _install_stub() -> None:
    try:
        import app.marketing.store  # noqa: F401  D1 已合併：用正式程式
        return
    except ImportError:
        pass
    import app
    spec = importlib.util.spec_from_file_location("app.marketing", FIXTURES / "__init__.py",
                                                  submodule_search_locations=[str(FIXTURES)])
    mod = importlib.util.module_from_spec(spec)
    sys.modules["app.marketing"] = mod
    spec.loader.exec_module(mod)
    app.marketing = mod


@pytest.fixture()
def wired(client, monkeypatch):
    _install_stub()
    from app import main, workflows
    from app.api_marketing import router
    from app.llm.providers import mock_provider
    from app.tools import marketing_workbench as mw
    from app.workflows.marketing_campaign import WORKFLOW
    if "marketing_campaign" not in workflows.WORKFLOWS:
        monkeypatch.setitem(workflows.WORKFLOWS, "marketing_campaign", WORKFLOW)
    if not any(getattr(r, "path", "").startswith("/api/marketing") for r in main.app.router.routes):
        main.app.include_router(router)
    original = mock_provider.MockProvider.complete
    if "mock_marketing" not in Path(mock_provider.__file__).read_text(encoding="utf-8"):
        def complete(self, system, messages, tools):
            if any(t.name == "draft_copy" for t in tools):
                from app.llm.providers.mock_marketing import complete as mk
                return mk(system, messages, tools)
            return original(self, system, messages, tools)
        monkeypatch.setattr(mock_provider.MockProvider, "complete", complete)
    from app.compliance.store import get_store
    get_store().reset()
    mw.reset()
    yield client
    mw.reset()


def _run(client, message: str | None = None, cid: str = "MK-001") -> list[dict]:
    return events_of(client.post(f"/api/marketing/campaigns/{cid}/run", json={"message": message} if message else {}))


def _card(events) -> dict:
    return next(e for e in events if e["type"] == "confirmation_required")


def _confirm(client, action_id: str, cid: str = "MK-001", approve: bool = True):
    return client.post(f"/api/marketing/campaigns/{cid}/actions/{action_id}", json={"approve": approve})


def _ctx(cid: str = "MK-001", role: str = "marketing_planner"):
    from app.agent.session import Session
    from app.main import store
    from app.tools.registry import ToolContext
    s = Session(session_id="t", customer_id=cid, workflow_id="marketing_campaign")
    s.actor = {"user_id": "MK01", "name": "蔡企劃（虛構）", "role": role}
    return ToolContext(store=store, customer_id=cid, session=s)


def _tool(name):
    from app.tools.registry import load_tools
    return load_tools()[name]


def _plan_ready(ctx):
    """不經模型，直接把 MK-001 做到「文案都通過」。"""
    from app.llm.providers.mock_marketing import FIRST_DRAFT, _fix
    from app.tools import marketing_workbench as mw
    base = mw.ms_campaign(ctx.customer_id)
    _tool("get_campaign").handler({}, ctx)
    _tool("build_segment").handler({"conditions": base["segment_conditions"]}, ctx)
    _tool("screen_audience").handler({}, ctx)
    _tool("estimate_campaign").handler({}, ctx)
    product = mw.wealth_product("WP-004")
    for ch in mw.CHANNELS:
        text = FIRST_DRAFT[ch].format(name=product["name"], pid="WP-004", rr=2, currency="美元")
        for _ in range(3):
            r = _tool("draft_copy").handler({"channel": ch, "text": text}, ctx)
            if r["status"] == "saved":
                break
            text = _fix(ch, text, r["blocks"])
        assert r["status"] == "saved", (ch, r)
    return mw.work(ctx.customer_id)


# ---------------------------------------------------------------- T-HN-092
def test_T_HN_092_registered_and_permissions(wired):
    client = wired
    assert any(w["workflow_id"] == "marketing_campaign" for w in client.get("/api/workflows").json())
    assert client.get("/api/marketing/campaigns").status_code == 200          # 管理員
    login_as(client, "A001")                                                   # 理專：不能用行銷 API
    assert client.get("/api/marketing/campaigns").status_code == 403
    assert client.post("/api/marketing/campaigns/MK-001/run", json={}).status_code == 403
    assert client.get("/api/marketing/tasks").status_code == 200
    login_as(client, "MK01")                                                   # 行銷企劃：不能讀理專任務
    assert client.get("/api/marketing/campaigns").status_code == 200
    assert client.get("/api/marketing/opportunities").status_code == 200
    assert client.get("/api/marketing/tasks").status_code == 403
    login_as(client, "CP01")
    assert client.get("/api/marketing/campaigns/MK-001").status_code == 403


# ---------------------------------------------------------------- T-HN-099
def test_T_HN_099_plan_numbers_traced(wired):
    ctx = _ctx()
    _tool("get_campaign").handler({}, ctx)
    from app.tools import marketing_workbench as mw
    base = mw.ms_campaign("MK-001")
    seg = _tool("build_segment").handler({"conditions": base["segment_conditions"]}, ctx)
    bad = _tool("write_plan_section").handler({"section_id": "p1_background", "text": "預估可新增 98,765 萬資產。"}, ctx)
    assert bad["status"] == "rejected" and any(p["kind"] == "number" for p in bad["problems"])
    ok = _tool("write_plan_section").handler({"section_id": "p1_background", "text": f"符合條件 {seg['count']} 位。"}, ctx)
    assert ok["status"] == "saved"
    banned = _tool("write_plan_section").handler({"section_id": "p8_risks", "text": "本商品保證獲利。"}, ctx)
    assert banned["status"] == "rejected" and banned["problems"][0]["kind"] == "phrase"
    assert _tool("write_plan_section").handler({"section_id": "p3_screening", "text": "x"}, ctx)["status"] == "rejected"


# ---------------------------------------------------------------- T-HN-100
def test_T_HN_100_copy_precheck(wired):
    from app.tools.marketing_workbench import precheck
    line = precheck("line", "【示範銀行】穩穩領息的配置，歡迎預約理專。不想再收到行銷訊息，請點選「拒收行銷訊息」。")
    assert not line["ok"] and any(r["rule_id"] == "R-CP01" for r in line["results"])
    sms = precheck("sms", "【示範銀行】您的定存將到期，歡迎預約理專健診。")
    assert not sms["ok"] and any(r["rule_id"] == "R-MK10" for r in sms["results"])
    assert precheck("sms", "【示範銀行】您的定存將到期，歡迎預約理專健診，拒收請回覆N")["ok"]
    long = precheck("sms", "【示範銀行】" + "歡迎預約理專資產健診" * 8 + "拒收請回覆N")
    assert not long["ok"] and any("字上限" in r["message"] for r in long["results"])
    fund = precheck("edm", "【示範銀行】示範全球投資等級債券基金近一年報酬 8.5%，歡迎洽詢。如不願再收到本行行銷郵件，請點選「取消訂閱」。")
    assert any(r["rule_id"] == "R-MK11" and r["severity"] == "BLOCK" for r in fund["results"])


# ---------------------------------------------------------------- T-HN-101
def test_T_HN_101_submit_to_compliance_and_revision(wired, monkeypatch):
    from app.compliance.store import get_store
    from app.tools import marketing_workbench as mw
    monkeypatch.setattr(mw, "is_mock_mode", lambda: False)   # 真實模式：等 C 核決
    ctx = _ctx()
    w = _plan_ready(ctx)
    before = len(get_store().cases())
    card = _tool("submit_copy_to_compliance").describe_action({}, ctx)
    assert card["title"] == "送法遵檢核"
    r = _tool("submit_copy_to_compliance").handler({}, ctx)
    cases = get_store().cases()
    assert len(cases) == before + 1
    case = get_store().case(r["case_id"])
    assert case.source_workflow == "marketing_campaign" and case.submitter_dept == "行銷企劃部"
    assert mw.compliance_text(w).startswith("審查中")
    # C 修改後同意：新版本改了 LINE 文案 → D 的文案換成修訂稿
    pages = list(case.current().pages)
    i = next(n for n, p in enumerate(pages) if p.startswith("【LINE】"))
    pages[i] = pages[i] + "（法遵修訂）"
    get_store().add_version(case.case_id, pages, "revise")
    case.opinion.chosen, case.opinion.signed_by, case.status = "conditional", "許主管（虛構）", "signed"
    pub = mw.campaign_public("MK-001")
    assert pub["copies"]["line"]["text"].endswith("（法遵修訂）") and pub["copies"]["line"]["by"] == "compliance"
    assert pub["compliance"].startswith("修改後同意")


# ---------------------------------------------------------------- T-HN-102
def test_T_HN_102_dispatch_gate(wired):
    from app.bank.store import BankError
    from app.tools import marketing_workbench as mw
    ctx = _ctx()
    w = _plan_ready(ctx)
    with pytest.raises(BankError):                       # 主管未核准、法遵未核決
        _tool("dispatch_leads").describe_action({}, ctx)
    _tool("submit_copy_to_compliance").handler({}, ctx)  # mock 模式：修改後同意
    with pytest.raises(BankError):                       # 行銷專員不能核准
        _tool("submit_plan_for_approval").handler({}, ctx)
    with pytest.raises(BankError):                       # 主管還沒核准
        _tool("dispatch_leads").describe_action({}, ctx)
    head = _ctx(role="marketing_head")
    _tool("submit_plan_for_approval").handler({}, head)
    assert _tool("dispatch_leads").describe_action({}, ctx)["title"] == "派發名單給理專"
    with pytest.raises(BankError):
        _tool("dispatch_leads").handler({}, ctx)
    r = _tool("dispatch_leads").handler({}, head)
    cap = int(mw.ms_policy()["max_leads_per_advisor"])
    assert r["task_count"] == sum(r["per_advisor"].values()) == len(mw.TASKS)
    assert all(n <= cap for n in r["per_advisor"].values())
    final = w.screen["final"]
    for adv, n in r["per_advisor"].items():
        assert n == min(cap, sum(1 for x in final if x["advisor_id"] == adv))


# ---------------------------------------------------------------- T-HN-103
def test_T_HN_103_advisor_tasks_and_opt_out(wired):
    client = wired
    from app.tools import marketing_workbench as mw
    ctx = _ctx()
    _plan_ready(ctx)
    _tool("submit_copy_to_compliance").handler({}, ctx)
    head = _ctx(role="marketing_head")
    _tool("submit_plan_for_approval").handler({}, head)
    _tool("dispatch_leads").handler({}, head)
    login_as(client, "A001")
    tasks = client.get("/api/marketing/tasks").json()
    assert tasks and all(t["advisor_id"] == "A001" for t in tasks)
    w003 = next(t for t in tasks if t["customer_id"] == "W003")
    assert w003["tag"] == "年底定存"
    assert mw.campaign_tags(["W003"])["W003"][0]["tag"] == "年底定存"
    other = next((t for t in mw.TASKS if t["advisor_id"] != "A001"), None)
    if other:
        assert client.patch(f"/api/marketing/tasks/{other['task_id']}", json={"status": "contacted"}).status_code == 403
    r = client.patch(f"/api/marketing/tasks/{w003['task_id']}", json={"status": "declined", "opt_out": True})
    assert r.status_code == 200 and r.json()["opt_out"]
    assert mw.ms_customer("W003")["opt_out"] is True
    screen = mw.ms_screen(["W003"], "WP-004", {})
    assert screen["final_count"] == 0 and screen["excluded"][0]["rule_id"] == "R-MK01"


# ---------------------------------------------------------------- T-HN-104
SEND_PATTERNS = re.compile(r"^\s*(import|from)\s+(smtplib|twilio|linebot|sendgrid|email\.mime)\b|api\.line\.me|notify-api\.line\.me"
                           r"|\.send_message\(|client\(\s*['\"](ses|sns|pinpoint)['\"]", re.M)


def test_T_HN_104_no_sending():
    files = [p for p in (REPO / "backend" / "app").rglob("*.py")
             if "marketing" in p.name or p.parent.name == "marketing"
             or p.name in ("draft_copy.py", "dispatch_leads.py", "submit_copy_to_compliance.py", "build_segment.py",
                           "screen_audience.py", "estimate_campaign.py", "get_campaign.py", "suggest_opportunities.py",
                           "submit_plan_for_approval.py", "write_plan_section.py")]
    assert len(files) >= 13
    offenders = [str(p) for p in files if SEND_PATTERNS.search(p.read_text(encoding="utf-8"))]
    assert not offenders, offenders


# ---------------------------------------------------------------- T-HN-105
def test_T_HN_105_mock_end_to_end(wired, no_network):
    client = wired
    from app.tools import marketing_workbench as mw
    login_as(client, "MK01")
    ev = _run(client)
    assert ev[0]["type"] == "session" and ev[-1] == {"type": "done", "status": "completed"}
    funnel = next(e for e in ev if e["type"] == "funnel_updated")["screen"]["funnel"]
    assert sum(1 for f in funnel if f["removed"] > 0) >= 4                  # 四層都有剔除
    checks = [e for e in ev if e["type"] == "copy_checked"]
    blocks = [e for e in checks if e["copy"]["status"] == "blocked"]
    assert len(blocks) >= 2
    assert any(any(r["rule_id"] == "R-CP01" for r in e["copy"]["check"]["results"]) for e in blocks)
    assert any(any(r["rule_id"] == "R-MK10" for r in e["copy"]["check"]["results"]) for e in blocks)
    pub = client.get("/api/marketing/campaigns/MK-001").json()
    assert all(pub["copies"][ch]["status"] == "ok" for ch in mw.CHANNELS)
    assert all(p["done"] for p in pub["progress"])
    assert all(s["text"] for s in pub["plan"] if s["writable"])
    # 三張確認卡依序出現
    order = []
    card = _card(_run(client, "送法遵檢核"))
    order.append(card["tool"])
    ev = events_of(_confirm(client, card["action_id"]))
    assert ev[-1]["status"] == "completed" and "修改後同意" in [e for e in ev if e["type"] == "message"][-1]["text"]
    card = _card(_run(client, "送主管核准"))
    order.append(card["tool"])
    assert _confirm(client, card["action_id"]).status_code == 403          # 行銷專員不能確認
    login_as(client, "MK02")
    assert events_of(_confirm(client, card["action_id"]))[-1]["status"] == "completed"
    card = _card(_run(client, "派發名單"))
    order.append(card["tool"])
    ev = events_of(_confirm(client, card["action_id"]))
    assert ev[-1]["status"] == "completed"
    assert order == ["submit_copy_to_compliance", "submit_plan_for_approval", "dispatch_leads"]
    w = mw.work("MK-001")
    a001 = sum(1 for x in w.screen["final"] if x["advisor_id"] == "A001")
    assert w.dispatch["per_advisor"]["A001"] == min(a001, int(mw.ms_policy()["max_leads_per_advisor"]))
    login_as(client, "A001")
    tasks = client.get("/api/marketing/tasks").json()
    assert len(tasks) == w.dispatch["per_advisor"]["A001"] and any(t["customer_id"] == "W003" for t in tasks)
    from app.api_marketing import advisor_todos, home_posters
    assert advisor_todos({"role": "advisor", "user_id": "A001"})[0]["title"].startswith("行銷任務：")
    posters = home_posters({"role": "marketing_head", "user_id": "MK02"})
    assert set(posters) == {"opportunities", "campaigns_running", "plan_pending"}
    json.dumps(posters, ensure_ascii=False)
