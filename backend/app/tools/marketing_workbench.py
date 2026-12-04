"""流程 D 行銷企劃：工具與 API 共用的「活動工作底稿」＋呼叫 D1 後端引擎的轉接層（不是工具，沒有 TOOL）。

為什麼放這裡：D2 只能改 tools／workflows／api_marketing／mock_marketing；主代理合併時可以整檔搬到
`backend/app/marketing/workbench.py`（工具與 API 只 import 這個檔，搬了改 import 路徑即可）。

1. **D1 轉接層**（`_ms()` 開頭的幾個函式）：全部對 D1 的呼叫集中在這裡，對齊 D1 時只改這一段。
   app.marketing 一律在函式裡 import（D1 沒合併時，工具註冊表載入本檔也不會壞）。
2. **工作底稿**（`Work`，記憶體，按「重置 Demo」清空＝`reset()`）：每個活動的客群、漏斗、預估、企劃書段落、
   文案與預檢、法遵案件、主管核准、派發；數字追溯用的 facts；搜過的知識庫段落。
3. **行銷任務**（`TASKS`）：派發後給理專的「聯繫這位客戶」待辦（F-140、F-141）。
4. **文案預檢**（`precheck`）：直接呼叫流程 C 的 `run_ad_rules`（規則只維持一份）＋R-MK10、R-MK11、簡訊字數。
5. **法遵**：送審用流程 C 的 `compliance.store.get_store().create_case(...)`；C 拿不到時回固定 mock（CP-1xx、審查中）。
   C 核決「修改後同意」時，文案換成 C 最新版本（每個通路一頁，頁首「【通路】」）。

鐵律 23：名單由程式產生；鐵律 24：本檔與所有流程 D 程式都不發送任何簡訊、LINE、Email。
"""
from __future__ import annotations

import datetime as _dt
import re
import threading
from dataclasses import dataclass, field
from typing import Any

from ..bank.store import BankError

WORKFLOW_ID = "marketing_campaign"
CHANNELS = ("advisor_script", "line", "sms", "edm")
CHANNEL_LABEL = {"advisor_script": "理專話術", "line": "LINE", "sms": "簡訊", "edm": "EDM"}
MASS_CHANNELS = ("line", "sms", "edm")
STEPS = ((1, "讀目標與商品"), (2, "建客群"), (3, "篩名單"), (4, "預估成效"), (5, "寫企劃書"), (6, "寫文案"), (7, "完成"))
STATUS_LABEL = {"planning": "企劃中", "pending_compliance": "待法遵", "pending_approval": "待主管",
                "dispatched": "已派發", "closed": "已結案"}
STATUS_ALIASES = {v: k for k, v in STATUS_LABEL.items()}
PLAN_SECTIONS = (  # 企劃書（變更文件第 11 節）：(id, 標題, Agent 可寫)
    ("cover", "封面", False), ("p1_background", "一、背景與目標", True), ("p2_segment", "二、目標客群", True),
    ("p3_screening", "三、名單與合規篩選", False), ("p4_product", "四、商品與適合度", False),
    ("p5_copies", "五、通路與文案", False), ("p6_estimate", "六、預估成效與預算", False),
    ("p7_schedule", "七、執行時程與分工", True), ("p8_risks", "八、風險與注意事項", True))
WRITABLE = tuple(s for s, _, w in PLAN_SECTIONS if w)
AI_NOTICE = "本企劃書由 AI 協助撰寫草稿；名單、篩選、預估數字由程式計算，核准與派發由行銷主管決定。"
CONCLUSION_LABEL = {"approve": "同意", "conditional": "修改後同意", "reject": "不同意"}
TASK_STATUS = {"pending": "待聯繫", "contacted": "已聯繫", "interested": "有興趣", "declined": "不需要"}
DEFAULT_POLICY = {"max_contacts_30d": 2, "max_leads_per_advisor": 40, "sms_max_chars": 70, "contact_days": 14,
                  "opt_out_text": {"sms": "拒收請回覆N", "line": "不想再收到行銷訊息，請於選單點選「拒收行銷訊息」",
                                   "edm": "如不願再收到本行行銷郵件，請點選信末「取消訂閱」"}}
BANK_NAME = "示範銀行"
OPT_OUT_PATTERNS = (r"拒收", r"退訂", r"取消訂閱", r"不想(?:再)?收到", r"不願(?:再)?收到", r"停止(?:接收|收到)")
# C 的 policy_compliance.json 還沒有 ad_extra_phrases 時的備援（內容同 README 15.5.2；C 的資料到位後就用 C 的）
FALLBACK_AD_EXTRA = {"banned": ["穩穩領", "不會虧", "零風險", "穩賺"], "need_source": ["最佳", "第一", "唯一"]}

_LOCK = threading.RLock()


# ================================================================ 1. D1 轉接層
def _ms():
    """D1：app.marketing.store.get_store()。"""
    try:
        from ..marketing.store import get_store
    except ImportError as exc:
        raise BankError("行銷資料模組還沒載入（app.marketing）") from exc
    return get_store()


def _get(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _plain(obj: Any) -> dict:
    """D1 的 Campaign 可能是 dict 或有 public() 的 dataclass。"""
    if isinstance(obj, dict):
        return obj
    if hasattr(obj, "public"):
        return obj.public()
    return dict(vars(obj))


def ms_policy() -> dict:
    try:
        pol = dict(_get(_ms(), "policy") or {})
    except BankError:
        pol = {}
    return {**DEFAULT_POLICY, **pol}


def ms_as_of() -> str:
    try:
        return str(_get(_ms(), "as_of") or "2026-11-30")
    except BankError:
        return "2026-11-30"


def ms_campaigns() -> list[dict]:
    return [_plain(c) for c in _ms().campaigns()]


def ms_campaign(campaign_id: str) -> dict:
    try:
        return _plain(_ms().campaign(campaign_id))
    except (KeyError, LookupError) as exc:
        raise BankError(f"沒有這個活動：{campaign_id}") from exc
    except Exception as exc:  # D1 可能自訂錯誤類別
        if type(exc).__name__.endswith("Error") and not isinstance(exc, BankError):
            raise BankError(f"沒有這個活動：{campaign_id}") from exc
        raise


def ms_create_campaign(data: dict) -> dict:
    return _plain(_ms().create_campaign(data))


def ms_customer(customer_id: str) -> dict:
    try:
        return _plain(_ms().customer(customer_id))
    except Exception as exc:
        raise BankError(f"沒有這位客戶：{customer_id}") from exc


def ms_advisors() -> list[dict]:
    try:
        return [_plain(a) for a in _ms().advisors()]
    except Exception:
        return []


def ms_set_opt_out(customer_id: str) -> None:
    """F-141：理專勾「拒絕行銷」→ 寫回客戶資料（之後所有活動 R-MK01 都會剔除）。"""
    s = _ms()
    if hasattr(s, "set_opt_out"):
        s.set_opt_out(customer_id, True)
    else:
        s.customer(customer_id)["opt_out"] = True


def ms_opportunities() -> list[dict]:
    from ..marketing.opportunities import suggest_opportunities
    return [_plain(o) for o in suggest_opportunities(_ms())]


def ms_build_segment(conditions: list[dict]) -> dict:
    """不合法的欄位或運算子：D1 丟 ValueError → 轉成 BankError 回給 Agent。"""
    from ..marketing.segment import build_segment
    try:
        return _plain(build_segment(_ms(), conditions))
    except ValueError as exc:
        raise BankError(f"客群條件不合法：{exc}") from exc


def ms_screen(customer_ids: list[str], product_id: str, manual_adds: dict[str, str]) -> dict:
    from ..marketing.screening import screen_audience
    return _plain(screen_audience(_ms(), customer_ids, product_id, manual_adds=manual_adds))


def ms_estimate(screen: dict, channels: list[str], product_id: str, budget: Any) -> dict:
    from ..marketing.estimate import estimate_campaign
    return _plain(estimate_campaign(_ms(), screen, channels, product_id, budget=budget))


def wealth_product(product_id: str) -> dict:
    if not product_id:
        return {}
    try:
        from ..wealth.store import get_wealth_store
        return get_wealth_store().product(product_id)
    except Exception:
        return {}


# ================================================================ 2. 工作底稿
@dataclass
class Work:
    campaign_id: str
    status: str | None = None                    # 覆寫 D1 的 status（送法遵／派發後）
    facts: list[float] = field(default_factory=list)
    fact_sources: list[str] = field(default_factory=list)
    citations: dict[str, dict] = field(default_factory=dict)
    progress: dict[int, bool] = field(default_factory=dict)
    segment: dict | None = None
    screen: dict | None = None
    estimate: dict | None = None
    manual_adds: dict[str, str] = field(default_factory=dict)
    sections: dict[str, dict] = field(default_factory=dict)
    copies: dict[str, dict] = field(default_factory=dict)
    compliance: dict = field(default_factory=dict)
    approval: dict = field(default_factory=dict)
    dispatch: dict = field(default_factory=dict)
    session_id: str = ""

    def add_facts(self, source: str, result: Any) -> None:
        from ..wealth.numbers import collect_facts
        values = collect_facts(result)
        self.facts.extend(values)
        if values and source not in self.fact_sources:
            self.fact_sources.append(source)


WORKS: dict[str, Work] = {}
TASKS: list[dict] = []


def reset() -> None:
    """「重置 Demo」：清空工作底稿與行銷任務；D1 的 store 也回到初始狀態（主代理在 /api/reset 呼叫）。"""
    with _LOCK:
        WORKS.clear()
        TASKS.clear()
    try:
        s = _ms()
        (getattr(s, "reset", None) or getattr(s, "reload"))()
    except Exception:
        pass


def work(campaign_id: str) -> Work:
    with _LOCK:
        if campaign_id not in WORKS:
            ms_campaign(campaign_id)  # 不存在就丟 BankError
            WORKS[campaign_id] = Work(campaign_id)
        return WORKS[campaign_id]


def campaign_of(ctx) -> tuple[dict, Work]:
    """工具用：session.customer_id 放活動編號（同流程 A 用 customer_id 放案號）。"""
    cid = ctx.customer_id
    base = ms_campaign(cid)
    return base, work(cid)


def product_id_of(base: dict) -> str:
    return str(base.get("product_id") or (base.get("product_ids") or [""])[0] or "")


def channels_of(base: dict) -> list[str]:
    ch = [c for c in (base.get("channels") or CHANNELS) if c in CHANNELS]
    return ch or list(CHANNELS)


def tag_of(base: dict) -> str:
    return str(base.get("tag") or str(base.get("name") or base.get("campaign_id")).split("・")[0][:4])


def period_of(base: dict) -> tuple[str, str]:
    p = base.get("period") or {}
    start = str(base.get("period_start") or (p.get("start") if isinstance(p, dict) else "") or "")
    end = str(base.get("period_end") or (p.get("end") if isinstance(p, dict) else "") or "")
    return start, end


def status_of(base: dict, w: Work | None) -> str:
    if w is not None and w.status:
        return w.status
    s = str(base.get("status") or "planning")
    return STATUS_ALIASES.get(s, s)


def mark_step(w: Work, step: int) -> dict:
    w.progress[step] = True
    return {"type": "campaign_progress", "campaign_id": w.campaign_id, "step": step,
            "label": dict(STEPS)[step], "done": True}


def progress_list(w: Work | None) -> list[dict]:
    return [{"step": n, "label": label, "done": bool(w and w.progress.get(n))} for n, label in STEPS]


def require_editable(w: Work) -> None:
    if w.dispatch.get("status") == "dispatched":
        raise BankError("名單已派發，活動內容已鎖定")


# ---- 客群 → 篩選 → 預估（程式算；API 改條件也走這裡） ----
def apply_segment(w: Work, base: dict, conditions: list[dict]) -> dict:
    seg = ms_build_segment(conditions)
    w.segment = {k: v for k, v in seg.items()}
    w.add_facts("build_segment", {k: v for k, v in seg.items() if k != "customer_ids"})
    return w.segment


def apply_screen(w: Work, base: dict) -> dict:
    if not w.segment:
        raise BankError("還沒有客群，請先用 build_segment 建立客群條件")
    screen = ms_screen(list(w.segment.get("customer_ids") or []), product_id_of(base), dict(w.manual_adds))
    w.screen = screen
    w.add_facts("screen_audience", {k: v for k, v in screen.items() if k not in ("final", "excluded")})
    return screen


def apply_estimate(w: Work, base: dict) -> dict:
    if not w.screen:
        raise BankError("還沒有名單，請先用 screen_audience 篩名單")
    est = ms_estimate(w.screen, channels_of(base), product_id_of(base), base.get("budget"))
    w.estimate = est
    w.add_facts("estimate_campaign", est)
    return est


def segment_view(w: Work) -> dict | None:
    if not w.segment:
        return None
    return {k: v for k, v in w.segment.items() if k != "customer_ids"}


def screen_view(w: Work, limit: int | None = None) -> dict | None:
    if not w.screen:
        return None
    s = dict(w.screen)
    if limit is not None:
        s["final"] = list(s.get("final") or [])[:limit]
        s["excluded"] = list(s.get("excluded") or [])[:limit]
    return s


def funnel_summary(screen: dict | None) -> dict:
    """給模型看的漏斗摘要（不給整份名單：Agent 不能挑人，鐵律 23）。"""
    if not screen:
        return {}
    excl: dict[str, int] = {}
    for e in screen.get("excluded") or []:
        excl[e.get("rule_id", "")] = excl.get(e.get("rule_id", ""), 0) + 1
    return {"start": screen.get("start"), "funnel": screen.get("funnel"), "final_count": screen.get("final_count"),
            "by_advisor": screen.get("by_advisor"), "queued_count": len(screen.get("queued") or []),
            "kyc_update_count": len(screen.get("kyc_update") or []), "excluded_by_rule": excl}


# ================================================================ 3. 企劃書段落（數字追溯）
NEGATIONS = ("不", "非", "並非", "未", "無法", "不得", "不代表", "不是")


def _banned_phrases() -> list[str]:
    try:
        from ..compliance.store import get_store
        from ..compliance.rules import banned_list
        cs = get_store()
        policy = cs.policy or {}
        if not policy.get("ad_extra_phrases"):
            policy = {**policy, "ad_extra_phrases": FALLBACK_AD_EXTRA}
        return banned_list(policy, cs.banned_phrases)
    except Exception:
        from ..wealth.store import get_wealth_store
        return list(get_wealth_store().policy.get("banned_phrases", [])) + FALLBACK_AD_EXTRA["banned"]


def check_plan_text(w: Work, text: str, citations: dict[str, dict]) -> list[dict]:
    """T-HN-099：數字一定要在工具結果找得到；不能有禁用語；引用要是搜過的段落。"""
    from ..kb.citations import find_citations
    from ..wealth.numbers import untraced_numbers
    problems = []
    for raw in untraced_numbers(text, w.facts):
        problems.append({"kind": "number", "rule_id": "", "text": raw,
                         "message": f"數字「{raw}」在工具結果裡找不到；請改成工具算出來的值或刪掉"})
    for phrase in _banned_phrases():
        start = text.find(phrase)
        while start >= 0:
            before = text[max(0, start - 4):start]
            if not any(before.endswith(n) for n in NEGATIONS):
                problems.append({"kind": "phrase", "rule_id": "R-CP01", "text": phrase,
                                 "message": f"不能寫「{phrase}」（保本、保證獲利或誇大用語）"})
                break
            start = text.find(phrase, start + 1)
    for cid in find_citations(text):
        if cid not in citations:
            problems.append({"kind": "citation", "rule_id": "", "text": cid,
                             "message": f"引用 {cid} 不是這個活動搜過的段落；請先 search_bank_docs 再引用"})
    return problems


# ================================================================ 4. 文案預檢
def _c_policy() -> tuple[dict, list[str], list[dict]]:
    """流程 C 的 policy、禁用語主清單、貨架；C 不在時回空的（只跑 D 自己的規則＋備援禁用語）。"""
    try:
        from ..compliance.store import get_store
        cs = get_store()
        policy = dict(cs.policy or {})
        banned, shelf = list(cs.banned_phrases), list(cs.shelf)
    except Exception:
        policy, banned, shelf = {}, [], []
    if not policy.get("ad_extra_phrases"):
        policy["ad_extra_phrases"] = FALLBACK_AD_EXTRA
    if not shelf:
        try:
            from ..wealth.store import get_wealth_store
            shelf = get_wealth_store().products()
        except Exception:
            shelf = []
    return policy, banned, shelf


def _fallback_ad_rules(text: str, banned: list[str]) -> list[dict]:
    out = []
    for phrase in banned:
        pos = text.find(phrase)
        if pos >= 0 and not any(text[max(0, pos - 4):pos].endswith(n) for n in NEGATIONS):
            out.append({"rule_id": "R-CP01", "title": "保本、保證獲利類用語", "severity": "BLOCK",
                        "message": f"使用保本或保證獲利類用語「{phrase}」", "evidence": {"phrase": phrase},
                        "basis": ["KB-REG-08"], "page": 1, "quote": phrase, "key": f"phrase:{phrase}",
                        "scope": "span", "offset": pos})
    return out


def _mk(rule_id: str, message: str, quote: str = "", severity: str = "BLOCK", evidence: dict | None = None,
        title: str = "") -> dict:
    return {"rule_id": rule_id, "title": title, "severity": severity, "message": message, "evidence": evidence or {},
            "basis": [], "page": 1, "quote": quote, "key": rule_id, "scope": "document" if not quote else "span",
            "offset": -1}


def _fund_mentions(text: str, shelf: list[dict]) -> list[str]:
    names = []
    for p in shelf:
        pid, name = str(p.get("product_id") or ""), str(p.get("name") or "")
        if (pid and pid in text) or (name and name in text):
            names.append(name or pid)
    return names


RETURN_NUMBER = re.compile(r"(?:報酬|配息|殖利率|收益|年化|績效|漲)[^。；\n]{0,8}?\d+(?:\.\d+)?\s*%|\d+(?:\.\d+)?\s*%")


def precheck(channel: str, text: str, product_id: str = "") -> dict:
    """F-137：C 的 run_ad_rules（R-CP01～15）＋R-MK10（大眾通路要有拒絕行銷方式與本行名稱）＋R-MK11（大眾通路
    不能點名基金附報酬數字）＋簡訊字數上限。BLOCK 或字數超過 → ok=False。純程式，不經模型。"""
    policy, banned, shelf = _c_policy()
    mpol = ms_policy()
    mass = channel in MASS_CHANNELS
    pages = [text]
    try:
        from ..compliance.rules import run_ad_rules
        doc_type, products = ("other", []) if mass else ("fund" if product_id else "other", [product_id] if product_id else [])
        results = list(run_ad_rules(pages, doc_type, products, policy, banned, shelf=shelf))
    except ImportError:
        results = _fallback_ad_rules(text, banned + FALLBACK_AD_EXTRA["banned"])
    if mass:
        bank = str(policy.get("bank_name") or BANK_NAME)
        lack = []
        if not any(re.search(p, text) for p in OPT_OUT_PATTERNS):
            lack.append("拒絕行銷方式")
        if bank not in text:
            lack.append(f"本行名稱（{bank}）")
        if lack:
            opt = (mpol.get("opt_out_text") or {}).get(channel, "")
            results.append(_mk("R-MK10", f"{CHANNEL_LABEL[channel]}文案缺{'、'.join(lack)}（首次行銷要提供拒絕方式）",
                               evidence={"missing": lack, "opt_out_text": opt, "bank_name": bank},
                               title="大眾通路要附拒絕行銷方式與本行名稱"))
        funds = _fund_mentions(text, shelf)
        m = RETURN_NUMBER.search(text)
        if funds and m:
            results.append(_mk("R-MK11", f"大眾通路不能點名特定基金（{'、'.join(funds)}）並附報酬數字「{m.group(0)}」；只能邀約面談或介紹主題",
                               quote=m.group(0), evidence={"funds": funds, "number": m.group(0)},
                               title="大眾通路不點名基金附報酬"))
    length = len(re.sub(r"\s", "", text))
    limit = int(mpol.get("sms_max_chars") or 70)
    if channel == "sms" and length > limit:
        results.append(_mk("", f"簡訊 {length} 字，超過 {limit} 字上限", severity="BLOCK",
                           evidence={"length": length, "limit": limit}, title="簡訊字數"))
    blocks = sum(1 for r in results if r.get("severity") == "BLOCK")
    warns = sum(1 for r in results if r.get("severity") == "WARN")
    return {"ok": blocks == 0, "block_count": blocks, "warn_count": warns, "length": length, "results": results}


def save_copy(w: Work, channel: str, text: str, by: str, product_id: str) -> dict:
    check = precheck(channel, text, product_id)
    old = w.copies.get(channel) or {"history": []}
    version = len(old.get("history") or []) + 1
    entry = {"version": version, "text": text, "by": by, "ok": check["ok"],
             "rules": [r.get("rule_id") for r in check["results"] if r.get("severity") == "BLOCK"]}
    w.copies[channel] = {"channel": channel, "label": CHANNEL_LABEL[channel], "text": text, "by": by,
                         "status": "ok" if check["ok"] else "blocked", "check": check, "version": version,
                         "history": list(old.get("history") or []) + [entry]}
    return w.copies[channel]


def copy_event(w: Work, channel: str) -> dict:
    return {"type": "copy_checked", "campaign_id": w.campaign_id, "channel": channel, "copy": w.copies[channel]}


# ================================================================ 5. 法遵（流程 C）
def pack_pages(w: Work, channels: list[str]) -> list[str]:
    return [f"【{CHANNEL_LABEL[ch]}】\n{w.copies[ch]['text']}" for ch in channels if ch in w.copies]


def _unpack(pages: list[str]) -> dict[str, str]:
    by_label = {v: k for k, v in CHANNEL_LABEL.items()}
    out = {}
    for p in pages:
        m = re.match(r"\s*【([^】]+)】\s*\n?(.*)", p or "", re.S)
        if m and m.group(1) in by_label:
            out[by_label[m.group(1)]] = m.group(2).strip()
    return out


def c_create_case(title: str, pages: list[str]) -> dict:
    """F-138：建立 C1 案件（source_workflow=marketing_campaign）。C 拿不到時回固定 mock（CP-1xx、審查中）。"""
    try:
        from ..compliance.store import get_store
    except ImportError:
        n = 100 + len([w for w in WORKS.values() if w.compliance.get("case_id")]) + 1
        return {"case_id": f"CP-{n}", "status": "pending", "mock": True}
    case = get_store().create_case(title, "fund", "行銷企劃部", "行銷文案", pages=pages,
                                   source_workflow=WORKFLOW_ID)
    return {"case_id": case.case_id, "status": case.status, "mock": False}


def sync_compliance(w: Work) -> dict:
    """讀 C 的案件：已核決就用 C 的結論；「修改後同意」且 C 有新版本 → 文案換成 C 的修訂稿（T-HN-101）。"""
    comp = w.compliance
    if not comp.get("case_id") or comp.get("mock_c"):
        return comp
    try:
        from ..compliance.store import get_store
        case = get_store().case(comp["case_id"])
    except Exception:
        return comp
    chosen = getattr(case.opinion, "chosen", None)
    comp["c_status"] = case.status
    if chosen and (case.status == "signed" or getattr(case.opinion, "signed_by", "")):
        comp.update({"conclusion": chosen, "label": CONCLUSION_LABEL.get(chosen, chosen), "simulated": False,
                     "decided_by": case.opinion.signed_by, "status": "decided"})
        version = case.current()
        if chosen == "conditional" and version is not None and version.no > comp.get("applied_version", 1):
            revised = _unpack(version.pages)
            changed = []
            for ch, text in revised.items():
                if ch in w.copies and w.copies[ch]["text"] != text:
                    save_copy(w, ch, text, "compliance", "")
                    changed.append(ch)
            comp["applied_version"] = version.no
            comp["revised_channels"] = sorted(set(comp.get("revised_channels", []) + changed))
    return comp


def compliance_decided(w: Work) -> bool:
    sync_compliance(w)
    return w.compliance.get("conclusion") in ("approve", "conditional")


def compliance_text(w: Work) -> str:
    c = w.compliance
    if not c.get("case_id"):
        return "未送"
    if c.get("conclusion"):
        return f"{c.get('label')}（{c['case_id']}）" + ("・示範模式模擬" if c.get("simulated") else "")
    return f"審查中（{c['case_id']}）"


def is_mock_mode() -> bool:
    try:
        from ..llm.gateway import get_gateway
        return get_gateway().provider_name == "mock"
    except Exception:
        return False


MOCK_REVISION = ("advisor_script", "面談時請先確認客戶 KYC 風險屬性與商品風險等級相符，並說明配息可能由本金支付。")


def simulate_conditional(w: Work) -> None:
    """變更文件第 13 節：mock 模式下 C 回「修改後同意」並附一處修訂（只改 D 這邊的紀錄，C 的案件仍是審查中）。"""
    ch, sentence = MOCK_REVISION
    if ch in w.copies and sentence not in w.copies[ch]["text"]:
        save_copy(w, ch, w.copies[ch]["text"].rstrip() + sentence, "compliance", "")
    w.compliance.update({"conclusion": "conditional", "label": CONCLUSION_LABEL["conditional"], "simulated": True,
                         "status": "decided", "revised_channels": [ch],
                         "revisions": [{"channel": ch, "added": sentence, "note": "法遵修訂：補充適合度確認與配息來源說明"}]})


# ================================================================ 6. 派發與行銷任務
def dispatch_problems(w: Work) -> list[str]:
    problems = []
    if not w.screen or not w.screen.get("final_count"):
        problems.append("還沒有最終名單")
    if w.approval.get("status") != "approved":
        problems.append("行銷主管還沒核准企劃")
    if not compliance_decided(w):
        problems.append("法遵還沒核決（要「同意」或「修改後同意」）")
    if w.dispatch.get("status") == "dispatched":
        problems.append("名單已經派發過")
    return problems


def plan_dispatch(w: Work) -> dict:
    """依名單裡每位客戶原本的理專分派；每位理專上限 max_leads_per_advisor（R-MK09），超過的排到下一波。"""
    cap = int(ms_policy().get("max_leads_per_advisor") or 40)
    per: dict[str, list[dict]] = {}
    queued = list((w.screen or {}).get("queued") or [])
    for row in (w.screen or {}).get("final") or []:
        adv = str(row.get("advisor_id") or "")
        if len(per.setdefault(adv, [])) >= cap:
            queued.append(row.get("customer_id"))
            continue
        per[adv].append(row)
    return {"per_advisor": per, "queued": queued, "cap": cap}


def create_tasks(w: Work, base: dict, plan: dict, by: str) -> dict:
    now = _dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    n = 0
    counts = {}
    for adv, rows in plan["per_advisor"].items():
        counts[adv] = len(rows)
        for row in rows:
            n += 1
            cid = row.get("customer_id")
            try:
                name = ms_customer(cid).get("name") or row.get("name")
            except BankError:
                name = row.get("name")
            TASKS.append({"task_id": f"LT-{w.campaign_id.replace('-', '')}-{n:04d}", "campaign_id": w.campaign_id,
                          "campaign_name": base.get("name", ""), "tag": tag_of(base), "customer_id": cid,
                          "customer_name": name, "advisor_id": adv, "channels": row.get("channels", []),
                          "status": "pending", "status_label": TASK_STATUS["pending"], "opt_out": False, "note": "",
                          "created_at": now, "updated_at": now})
    w.dispatch = {"status": "dispatched", "at": now, "by": by, "per_advisor": counts, "task_count": n,
                  "queued": len(plan["queued"]), "cap": plan["cap"]}
    w.status = "dispatched"
    return w.dispatch


def tasks_for(advisor_id: str | None = None, campaign_id: str | None = None) -> list[dict]:
    return [t for t in TASKS if (advisor_id is None or t["advisor_id"] == advisor_id)
            and (campaign_id is None or t["campaign_id"] == campaign_id)]


def task_progress(campaign_id: str) -> dict:
    rows = tasks_for(campaign_id=campaign_id)
    out: dict[str, Any] = {k: sum(1 for t in rows if t["status"] == k) for k in TASK_STATUS}
    out["total"] = len(rows)
    by_adv: dict[str, dict] = {}
    for t in rows:
        d = by_adv.setdefault(t["advisor_id"], {k: 0 for k in TASK_STATUS} | {"total": 0})
        d[t["status"]] += 1
        d["total"] += 1
    out["by_advisor"] = by_adv
    return out


def campaign_tags(customer_ids: list[str] | None = None, advisor_id: str | None = None) -> dict[str, list[dict]]:
    """流程 B 客戶清單的活動標籤：customer_id → [{campaign_id, tag, task_id, status, status_label}]。"""
    out: dict[str, list[dict]] = {}
    wanted = None if customer_ids is None else set(customer_ids)
    for t in TASKS:
        if (wanted is not None and t["customer_id"] not in wanted) or (advisor_id and t["advisor_id"] != advisor_id):
            continue
        out.setdefault(t["customer_id"], []).append({k: t[k] for k in ("campaign_id", "tag", "task_id", "status",
                                                                          "status_label")})
    return out


# ================================================================ 7. 對外的活動內容（API、事件、確認卡共用）
def plan_view(base: dict, w: Work) -> list[dict]:
    start, end = period_of(base)
    product = wealth_product(product_id_of(base))
    est = w.estimate or {}
    days = int(ms_policy().get("contact_days") or 14)
    data = {
        "cover": {"campaign_id": base.get("campaign_id"), "name": base.get("name"), "owner": base.get("owner", ""),
                  "period_start": start, "period_end": end, "status_label": STATUS_LABEL.get(status_of(base, w), ""),
                  "ai_notice": AI_NOTICE},
        "p2_segment": segment_view(w),
        "p3_screening": funnel_summary(w.screen),
        "p4_product": {"product_id": product.get("product_id"), "name": product.get("name"), "rr": product.get("rr"),
                       "currency": product.get("currency"),
                       "may_pay_from_capital": (product.get("distribution") or {}).get("may_pay_from_capital"),
                       "elderly_note": "高齡客戶（65 歲以上）僅限理專面談，並加強說明（R-MK04）"} if product else None,
        "p5_copies": {"copies": {ch: {"text": c["text"], "ok": c["check"]["ok"], "block_count": c["check"]["block_count"],
                                      "warn_count": c["check"]["warn_count"]} for ch, c in w.copies.items()},
                      "compliance": compliance_text(w)},
        "p6_estimate": est or None,
        "p7_schedule": {"dispatch_date": start, "contact_days": days, "period_end": end},
    }
    out = []
    for sid, title, writable in PLAN_SECTIONS:
        s = w.sections.get(sid) or {}
        out.append({"section_id": sid, "title": title, "writable": writable, "text": s.get("text", ""),
                    "updated_by": s.get("by", ""), "check": s.get("check"), "data": data.get(sid)})
    return out


def pending_actions(w: Work) -> list[dict]:
    if not w.session_id:
        return []
    try:
        from ..main import sessions
        session = sessions.get(w.session_id)
    except Exception:
        return []
    if session is None:
        return []
    return [{"action_id": p.action_id, "tool": p.tool, "card": p.card, "session_id": w.session_id}
            for p in session.pending if p.status == "pending"]


def summary_row(base: dict) -> dict:
    w = WORKS.get(base["campaign_id"])
    if w is not None:
        sync_compliance(w)
    product = wealth_product(product_id_of(base))
    start, end = period_of(base)
    status = status_of(base, w)
    return {"campaign_id": base["campaign_id"], "name": base.get("name", ""), "tag": tag_of(base),
            "status": status, "status_label": STATUS_LABEL.get(status, status), "product_id": product_id_of(base),
            "product_name": product.get("name", ""), "objective": base.get("objective", ""),
            "budget": base.get("budget"), "period_start": start, "period_end": end,
            "audience_count": (w.screen or {}).get("final_count") if w else None,
            "compliance": compliance_text(w) if w else "未送",
            "approval_status": (w.approval.get("status") if w else None) or "none",
            "dispatched": bool(w and w.dispatch.get("status") == "dispatched")}


def campaign_public(campaign_id: str) -> dict:
    base = ms_campaign(campaign_id)
    w = work(campaign_id)
    sync_compliance(w)
    product = wealth_product(product_id_of(base))
    return {**summary_row(base), "owner": base.get("owner", ""), "channels": channels_of(base),
            "opportunity_id": base.get("opportunity_id"), "product_rr": product.get("rr"),
            "segment_conditions": base.get("segment_conditions") or [],
            "segment": segment_view(w), "screen": screen_view(w), "estimate": w.estimate,
            "plan": plan_view(base, w), "ai_notice": AI_NOTICE,
            "copies": {ch: w.copies.get(ch) for ch in channels_of(base)},
            "compliance_detail": dict(w.compliance), "approval": dict(w.approval), "dispatch": dict(w.dispatch),
            "task_progress": task_progress(campaign_id), "progress": progress_list(w),
            "session_id": w.session_id, "pending_actions": pending_actions(w), "manual_adds": dict(w.manual_adds)}


def actor_role(ctx) -> str:
    actor = getattr(ctx.session, "actor", None) if ctx.session is not None else None
    return str((actor or {}).get("role") or "") if isinstance(actor, dict) else ""
