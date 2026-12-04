"""流程 E（投研報告，README 第 17 節）：月報的工作狀態與投研工具共用的小工具。本檔沒有 TOOL（registry 會略過）。

月報（ResearchReport）放在模組層級的記憶體（`REPORTS`，以報告編號為鍵），不放在 session.proposal：
首頁、主管發布、知識庫都要跨 session 讀；重置 Demo 時 `reset_reports()` 清掉（api_research.reset 會呼叫）。
Agent 的 session 用 customer_id＝報告編號（RS-2026-11），工具用 ctx.customer_id 找報告。

──── E1 介面（backend/app/research/；E1 還沒合併時測試掛 tests/fixtures/research_stub）────
所有對 E1 的呼叫都集中在本檔下面「E1 介面」一節，合併時只要對齊這裡：
    research.store.get_research_store() -> 物件：as_of、policy（policy_research.json）、news()、macro()、
                                            house_view_prev()（{"report_id","as_of","views":[{asset_class, view, reason}]}）、reports()
    research.snapshot.market_snapshot(as_of) -> {"as_of", "indices": [{index_id, name, r_1m, r_3m, r_ytd, r_1y, vol_1y, max_dd_1y, rank_1m}]}
    research.moves.detect_moves(as_of, policy) -> {"moves": [{move_id, index_id, name, r_1m, z, direction}], "signals": [...]}
    research.charts.make_chart(kind, snapshot=, moves=, macro=, as_of=) -> 圖表規格 dict（本檔補 chart_id）
    research.rules.check_research(view, policy, version) -> {"results", "block_count", "warn_count", "blocks", "warns"}
        view＝ResearchReport.rules_view(version)（形狀見該函式）。
"""
from __future__ import annotations

import json
import re
import threading
from dataclasses import dataclass, field
from typing import Any

from ..bank.store import BankError

# ---------------------------------------------------------------- 常數
STATUS_LABELS = {"drafting": "起草中", "reviewing": "審稿中", "pending_compliance": "待法遵", "pending_publish": "待發布",
                 "published": "已發布"}
VIEW_LABELS = {"overweight": "加碼", "neutral": "中立", "underweight": "減碼", "加碼": "加碼", "中立": "中立", "減碼": "減碼"}
# (section_id, 標題, Agent 可寫)
SECTIONS: tuple[tuple[str, str, bool], ...] = (
    ("rs0_cover", "封面", False),
    ("rs1_highlights", "一、一頁重點", True),
    ("rs2_market", "二、市場回顧", True),
    ("rs3_macro", "三、總經與事件", True),
    ("rs4_moves", "四、顯著變動", True),
    ("rs5_views", "五、資產觀點", True),
    ("rs6_risks", "六、風險情境", True),
    ("rs7_talking", "七、理專面談重點", True),
    ("rs9_appendix", "附、資料與方法、聲明", False),
)
WRITABLE = tuple(s for s, _, w in SECTIONS if w)
CLIENT_SECTIONS = ("rs0_cover", "rs1_highlights", "rs2_market", "rs5_views", "rs6_risks", "rs9_appendix")
ADVISOR_ONLY = ("rs7_talking",)
PROGRESS_STEPS = ("市場快照", "顯著變動", "新聞與總經", "圖表", "觀點表", "撰寫", "規則檢查", "完成")
TOOL_STEP = {"get_market_snapshot": 1, "detect_moves": 2, "get_news": 3, "get_macro": 3, "make_chart": 4,
             "propose_house_view": 5, "write_report_section": 6, "check_research": 7}
AI_NOTICE = "本報告由 AI 輔助撰寫，經研究員審閱、研究主管核准發布。"
DEFAULT_DISCLAIMERS = ("本報告為示範銀行研究部內部研究意見，僅供參考，不構成投資建議或要約。",
                       "資料來源：示範市場資料（模擬）、示範新聞與總經資料（虛構）。", AI_NOTICE)
CLIENT_WARNINGS = ("投資一定有風險，基金投資有賺有賠，申購前應詳閱公開說明書。",
                   "過去績效不代表未來表現，亦不保證最低投資收益。")
PLAIN_WORDS = {"加碼": "較看好（加碼）", "減碼": "較保守（減碼）", "利差": "利息差距（利差）", "殖利率": "利率（殖利率）"}
INTERNAL_PHRASES = ("我們要推", "主推", "話術", "業績")
STANDARD_PORTFOLIO = {"WP-010": 0.4, "WP-004": 0.3, "WP-014": 0.3}   # 風險情境用的標準組合（工程預設）
RESEARCH_DEPT = "財富管理部投資研究科"
AUTHOR = "江研究（虛構）"
KB_SECTION_CHARS = 460   # 每段進知識庫的字數上限：一段一個段落，段落 ID 跟段號對得上（RS-2026-11-05＝資產觀點）

ID_RE = re.compile(r"[A-Z]{1,3}-[A-Za-z0-9_]+(?:-[A-Za-z0-9_]+)*")
_BRACKET = re.compile(r"\[([^\[\]]+)\]")


def cited_ids(text: str) -> list[str]:
    out: dict[str, None] = {}
    for g in _BRACKET.findall(text or ""):
        for i in ID_RE.findall(g):
            out.setdefault(i, None)
    return list(out)


def view_label(v: Any) -> str:
    label = VIEW_LABELS.get(str(v or "").strip().lower()) or VIEW_LABELS.get(str(v or "").strip())
    if not label:
        raise BankError(f"觀點只能是 加碼／中立／減碼（overweight／neutral／underweight）：{v!r}")
    return label


def now_text() -> str:
    from ..wealth import audit
    return audit.now_text()


# ---------------------------------------------------------------- E1 介面（合併時只對齊這一節）
def rs_store():
    from ..research.store import get_research_store
    return get_research_store()


def _call(obj, name: str, default=None):
    v = getattr(obj, name, default)
    return v() if callable(v) else v


def data_as_of() -> str:
    return str(_call(rs_store(), "as_of", "2026-11-30") or "2026-11-30")


def data_policy() -> dict:
    return dict(_call(rs_store(), "policy", {}) or {})


def data_news() -> list[dict]:
    return list(_call(rs_store(), "news", []) or [])


def data_macro() -> list[dict]:
    return list(_call(rs_store(), "macro", []) or [])


def data_prev_view() -> dict:
    raw = _call(rs_store(), "house_view_prev", {}) or {}
    if isinstance(raw, list):
        raw = {"views": raw}
    return raw


def data_reports() -> list[dict]:
    return list(_call(rs_store(), "reports", []) or [])


def calc_snapshot(as_of: str) -> dict:
    from ..research.snapshot import market_snapshot
    return market_snapshot(as_of)


def calc_moves(as_of: str, policy: dict) -> dict:
    from ..research.moves import detect_moves
    return detect_moves(as_of, policy)


def calc_chart(kind: str, **kw) -> dict:
    from ..research.charts import make_chart
    return make_chart(kind, **kw)


def calc_rules(view: dict, policy: dict, version: str) -> dict:
    from ..research.rules import check_research
    return check_research(view, policy, version=version)


def disclaimers(policy: dict, as_of: str) -> list[str]:
    raw = policy.get("required_disclaimers") or []
    out = [(d.get("text") if isinstance(d, dict) else str(d)) for d in raw]
    out = [t for t in out if t] or list(DEFAULT_DISCLAIMERS) + [f"資料基準日：{as_of}。"]
    if AI_NOTICE not in out:
        out.append(AI_NOTICE)
    return out


# ---------------------------------------------------------------- 月報
@dataclass
class Section:
    section_id: str
    title: str
    writable: bool
    facts_text: str = ""          # 事實區：每句要有出處 [N-11-03]、[MC-01]、[D-GL_IG-1M]…
    view_text: str = ""           # 研究員觀點區：謹慎用語、不出現新數字
    updated_by: str = ""          # agent／researcher
    check: dict = field(default_factory=dict)
    generated: dict = field(default_factory=dict)   # 程式產生的表格（指數報酬表、總經表、觀點表…）

    def public(self) -> dict:
        return {"section_id": self.section_id, "title": self.title, "writable": self.writable,
                "facts_text": self.facts_text, "view_text": self.view_text, "sources": cited_ids(self.facts_text),
                "updated_by": self.updated_by, "check": self.check, "generated": self.generated}


@dataclass
class ResearchReport:
    report_id: str
    title: str
    as_of: str
    author: str = AUTHOR
    author_id: str | None = None
    created_at: str = ""
    kind: str = "research"
    sections: dict[str, Section] = field(default_factory=dict)
    results: dict[str, Any] = field(default_factory=dict)        # 工具名 → 最新結果
    fact_values: list[float] = field(default_factory=list)
    fact_index: dict[str, dict] = field(default_factory=dict)    # 證據 ID → {"kind", "date", "label"}
    prev_view: dict = field(default_factory=dict)
    house_view: dict[str, dict] = field(default_factory=dict)     # asset_class → 列
    charts: list[dict] = field(default_factory=list)
    checks: list[dict] = field(default_factory=list)
    revision_round: int = 0
    edits_since_check: bool = False
    review_questions: list[dict] = field(default_factory=list)
    review_runs: int = 0
    client: dict | None = None
    publish: dict = field(default_factory=dict)
    publish_request: dict | None = None
    session_id: str = ""
    progress: dict[int, bool] = field(default_factory=dict)
    citations: dict = field(default_factory=dict)   # 相容 session.proposal 介面（目前不放進 session）
    lock: threading.RLock = field(default_factory=threading.RLock, repr=False)

    # ---- 建立 ----
    @classmethod
    def new(cls, report_id: str, title: str, as_of: str) -> "ResearchReport":
        r = cls(report_id=report_id, title=title, as_of=as_of, created_at=now_text())
        for sid, t, w in SECTIONS:
            r.sections[sid] = Section(sid, t, w)
        r.prev_view = data_prev_view()
        for row in r.prev_view.get("views", []):
            label = view_label(row.get("view"))
            r.house_view[row["asset_class"]] = {"asset_class": row["asset_class"], "prev": label, "prev_reason": row.get("reason", ""),
                                                "view": label, "reason": "", "evidence_ids": [], "changed": False,
                                                "updated_by": ""}
        r.add_facts("policy", {k: v for k, v in data_policy().items() if isinstance(v, (int, float, dict))})
        r._stress()
        r.refresh_generated()
        return r

    def _stress(self) -> None:
        """第 6 段：沿用流程 B 的壓力測試（標準組合）；算不出來就留空，不讓報告建不起來。"""
        try:
            from ..wealth.store import get_wealth_store
            from ..wealth.stress import run_stress_test
            res = run_stress_test(get_wealth_store(), STANDARD_PORTFOLIO, amount=1_000_000)
        except Exception as exc:  # noqa: BLE001
            res = {"error": str(exc), "scenarios": []}
        self.results["stress"] = res
        self.add_facts("stress", res)

    # ---- 狀態 ----
    @property
    def proposal_id(self) -> str:
        return self.report_id

    @property
    def locked(self) -> bool:
        return bool(self.publish.get("published_at"))

    @property
    def latest_check(self) -> dict | None:
        return self.checks[-1] if self.checks else None

    def status(self) -> str:
        if self.locked:
            return "published"
        if self.publish_pending():
            return "pending_publish"
        comp = (self.client or {}).get("compliance") or {}
        if self.client and comp.get("status") != "signed":
            return "pending_compliance"
        if self.review_runs or self.client:
            return "reviewing"
        return "drafting"

    def publish_pending(self) -> bool:
        req = self.publish_request
        if not req:
            return False
        try:
            from ..main import sessions
        except Exception:  # noqa: BLE001
            return True
        s = sessions.get(req.get("session_id", ""))
        return bool(s and s.pending_action(req.get("action_id", "")))

    def require_editable(self) -> None:
        if self.locked:
            raise BankError(f"{self.report_id} 已發布，已鎖定")

    # ---- facts ----
    def add_facts(self, source: str, result: Any) -> None:
        from ..wealth.numbers import collect_facts
        self.fact_values.extend(collect_facts(result))
        self._register_ids(source, result)

    def _register_ids(self, source: str, obj: Any, inherited_date: str = "") -> None:
        if isinstance(obj, dict):
            date = str(obj.get("date") or obj.get("released_on") or obj.get("as_of") or inherited_date or "")
            label = obj.get("title") or obj.get("name") or ""
            for k, v in obj.items():
                if isinstance(v, str) and (k in ("news_id", "indicator_id", "data_id", "chart_id", "move_id", "fact_id")) and ID_RE.fullmatch(v):
                    self.fact_index.setdefault(v, {"kind": source, "date": date, "label": label})
                elif isinstance(v, dict) and k == "data_ids":
                    for metric, did in v.items():
                        if isinstance(did, str):
                            self.fact_index.setdefault(did, {"kind": source, "date": date, "label": f"{label} {metric}"})
                elif isinstance(v, (dict, list)):
                    self._register_ids(source, v, date)
        elif isinstance(obj, list):
            for x in obj:
                self._register_ids(source, x, inherited_date)

    def known_id(self, cid: str) -> bool:
        if cid in self.fact_index:
            return True
        if cid.startswith("KB-"):
            try:
                from ..kb.search import get_kb
                return cid in get_kb().by_id
            except Exception:  # noqa: BLE001
                return False
        return False

    def mark_progress(self, tool: str) -> dict | None:
        step = TOOL_STEP.get(tool)
        if not step:
            return None
        self.progress[step] = True
        return progress_event(self, step)

    # ---- 程式產生的內容 ----
    def refresh_generated(self) -> None:
        policy = data_policy()
        self.sections["rs0_cover"].generated = {
            "report_id": self.report_id, "title": self.title, "as_of": self.as_of, "author": self.author,
            "status": self.status(), "status_label": STATUS_LABELS[self.status()], "ai_notice": AI_NOTICE}
        snap = self.results.get("get_market_snapshot") or {}
        self.sections["rs2_market"].generated = {"indices": snap.get("indices", []),
                                                 "charts": [c for c in self.charts if c.get("kind") != "macro_bar"]}
        self.sections["rs3_macro"].generated = {"macro": (self.results.get("get_macro") or {}).get("indicators", []),
                                                "charts": [c for c in self.charts if c.get("kind") == "macro_bar"]}
        self.sections["rs4_moves"].generated = {"moves": (self.results.get("detect_moves") or {}).get("moves", []),
                                                "signals": (self.results.get("detect_moves") or {}).get("signals", [])}
        self.sections["rs5_views"].generated = {"house_view": self.house_view_rows()}
        stress = self.results.get("stress") or {}
        self.sections["rs6_risks"].generated = {"portfolio": stress.get("weights", {}), "scenarios": stress.get("scenarios", []),
                                                "disclaimer": stress.get("disclaimer", "")}
        self.sections["rs9_appendix"].generated = {
            "as_of": self.as_of, "sources": ["示範市場資料 data/wealth/market_monthly.json（模擬）", "示範新聞與事件（虛構）",
                                             "示範總經數據（虛構）"],
            "methods": [f"顯著變動：本月報酬超過過去 {policy.get('lookback_months', 60)} 個月月報酬 {policy.get('move_sigma', 2)} 個標準差",
                        "報酬、波動、最大回撤由程式計算（沿用流程 B 的計算）", "風險情境沿用流程 B 的壓力測試（標準組合）"],
            "disclaimers": disclaimers(policy, self.as_of)}

    def house_view_rows(self) -> list[dict]:
        return [dict(r) for r in self.house_view.values()]

    # ---- 規則檢查的輸入 ----
    def section_ids(self, version: str) -> tuple[str, ...]:
        return CLIENT_SECTIONS if version == "client" else tuple(s for s, _, _ in SECTIONS)

    def rules_view(self, version: str = "advisor") -> dict:
        """給 research.rules.check_research 的唯讀輸入（E1 介面）：
        {"report_id", "as_of", "version", "sections": [{section_id, title, facts_text, view_text, sources}],
         "house_view": [{asset_class, prev, view, reason, evidence_ids, changed}], "fact_values": [數字],
         "fact_ids": {證據 ID: {kind, date, label}}, "disclaimers": [聲明全文], "mentioned_products": [WP-xxx]}"""
        self.refresh_generated()
        if version == "client" and self.client:
            secs = [dict(s) for s in self.client["sections"]]
            discl = self.client.get("disclaimers", [])
        else:
            secs = [self.sections[s].public() for s in self.section_ids("advisor") if self.sections[s].writable]
            discl = self.sections["rs9_appendix"].generated["disclaimers"]
        text = "\n".join(s.get("facts_text", "") + "\n" + s.get("view_text", "") for s in secs)
        return {"report_id": self.report_id, "as_of": self.as_of, "version": version,
                "sections": [{k: s.get(k, "") for k in ("section_id", "title", "facts_text", "view_text")} | {"sources": cited_ids(s.get("facts_text", ""))}
                             for s in secs],
                "house_view": self.house_view_rows(), "fact_values": list(self.fact_values),
                "fact_ids": dict(self.fact_index), "disclaimers": list(discl),
                "mentioned_products": sorted(set(re.findall(r"WP-\d{3}", text)))}

    def reviewer_view(self) -> dict:
        """AI 審稿員看的唯讀快照：報告各段、觀點表、證據摘要、最新檢查。看不到撰寫 Agent 的對話。"""
        news = {n["news_id"]: n.get("title") for n in (self.results.get("get_news") or {}).get("news", []) if n.get("news_id")}
        macro = (self.results.get("get_macro") or {}).get("indicators", [])
        return {"report_id": self.report_id, "as_of": self.as_of,
                "sections": [self.sections[s].public() | {"generated": None} for s in WRITABLE],
                "house_view": self.house_view_rows(), "moves": (self.results.get("detect_moves") or {}).get("moves", []),
                "macro": macro, "news_titles": news,
                "latest_check": {k: (self.latest_check or {}).get(k) for k in ("round", "block_count", "warn_count", "blocks", "warns")}}

    def unanswered_high(self) -> list[str]:
        return [q["question_id"] for q in self.review_questions if q["severity"] == "high" and not q.get("answer")]

    def publish_problems(self) -> list[str]:
        out = []
        check = self.latest_check
        if check is None:
            out.append("還沒有跑規則檢查（check_research）")
        elif check.get("block_count"):
            out.append(f"最新規則檢查還有 BLOCK：{'、'.join(check.get('blocks', []))}")
        elif self.edits_since_check:
            out.append("檢查之後報告又改過：請再跑一次規則檢查")
        if not self.review_runs:
            out.append("還沒有請 AI 審稿員審稿")
        elif self.unanswered_high():
            out.append(f"AI 審稿員的 high 問題還沒處理：{'、'.join(self.unanswered_high())}")
        comp = (self.client or {}).get("compliance") or {}
        if not self.client:
            out.append("還沒有產生客戶版並送法遵")
        elif comp.get("status") != "signed":
            out.append("客戶版法遵還沒核決")
        elif comp.get("conclusion") == "reject":
            out.append("客戶版法遵不同意：請修改後重新送審")
        if self.locked:
            out.append("已發布")
        return out

    # ---- 對外 ----
    def public(self) -> dict:
        self.refresh_generated()
        status = self.status()
        check = self.latest_check or {}
        req = self.publish_request if self.publish_pending() else None
        return {
            "report_id": self.report_id, "proposal_id": self.report_id, "kind": "research", "title": self.title,
            "as_of": self.as_of, "author": self.author, "created_at": self.created_at,
            "status": status, "status_label": STATUS_LABELS[status], "locked": self.locked,
            "session_id": self.session_id,
            "sections": [self.sections[s].public() for s, _, _ in SECTIONS],
            "house_view": self.house_view_rows(), "prev_view": self.prev_view, "charts": self.charts,
            "facts": {k: v for k, v in self.fact_index.items()},
            "latest_check": self.latest_check, "checks": self.checks, "revision_round": self.revision_round,
            "edits_since_check": self.edits_since_check,
            "review_questions": self.review_questions, "review_runs": self.review_runs,
            "client": self.client, "publish": self.publish, "publish_request": req,
            "progress": [{"step": i, "label": label, "done": bool(self.progress.get(i))} for i, label in enumerate(PROGRESS_STEPS, 1)],
            "status_bar": {"block_count": check.get("block_count"), "warn_count": check.get("warn_count"),
                           "unanswered_high": len(self.unanswered_high()),
                           "compliance": ((self.client or {}).get("compliance") or {}).get("conclusion_label")
                           or ("待法遵核決" if self.client else "未送"),
                           "publish": STATUS_LABELS[status]},
            "publish_problems": self.publish_problems() if not self.locked else [],
        }

    def kb_markdown(self) -> str:
        """發布進知識庫的理專版（F-172）：一段一個段落，順序固定 → RS-2026-11-01 一頁重點 … -05 資產觀點 … -08 附錄。"""
        self.refresh_generated()
        lines = ["> 本文件為黑客松示範用虛構資料，與任何真實銀行無關。", ""]
        for sid, title, _ in SECTIONS:
            if sid == "rs0_cover":
                continue
            s = self.sections[sid]
            if sid == "rs5_views":
                rows = "；".join(f"{r['asset_class']} {r['prev']}→{r['view']}" + (f"（{r['reason']}）" if r.get("reason") and r["changed"] else "")
                                for r in self.house_view_rows())
                body = f"研究部本月對各類資產（股票、債券、美元）的看法：{rows}。\n{s.facts_text}\n{s.view_text}"
            elif sid == "rs9_appendix":
                g = s.generated
                body = f"資料基準日 {self.as_of}。" + "；".join(g.get("methods", [])) + "。\n" + "\n".join(g.get("disclaimers", []))
            else:
                body = f"{s.facts_text}\n{s.view_text}"
            body = " ".join(x.strip() for x in body.splitlines() if x.strip()) or "（本段無內容）"
            if len(body) > KB_SECTION_CHARS:
                body = body[:KB_SECTION_CHARS - 1] + "…"
            lines += [f"## {title}", "", body, ""]
        return "\n".join(lines)


# ---------------------------------------------------------------- 報告清單（記憶體）
REPORTS: dict[str, ResearchReport] = {}
_reports_lock = threading.Lock()


def report_meta(report_id: str) -> dict | None:
    try:
        return next((r for r in data_reports() if r.get("report_id") == report_id), None)
    except Exception:  # noqa: BLE001
        return None


def get_report(report_id: str, create: bool = True) -> ResearchReport | None:
    with _reports_lock:
        r = REPORTS.get(report_id)
        if r is not None or not create:
            return r
        meta = report_meta(report_id)
        if meta is None or meta.get("status") == "published":
            raise BankError(f"沒有可起草的報告：{report_id}")
        r = ResearchReport.new(report_id, meta.get("title") or f"{report_id} 市場月報", str(meta.get("as_of") or data_as_of()))
        REPORTS[report_id] = r
        return r


def reset_reports() -> None:
    with _reports_lock:
        REPORTS.clear()


def report_of(ctx) -> ResearchReport:
    r = get_report(ctx.customer_id)
    if ctx.session is not None and not r.session_id:
        r.session_id = ctx.session.session_id
    return r


# ---------------------------------------------------------------- 事件
def progress_event(r: ResearchReport, step: int, done: bool = True) -> dict:
    return {"type": "report_progress", "report_id": r.report_id, "step": step, "label": PROGRESS_STEPS[step - 1], "done": done}


def section_event(r: ResearchReport, section_ids: list[str]) -> dict:
    return {"type": "section_updated", "report_id": r.report_id, "section_ids": section_ids, "report": r.public()}


def house_view_event(r: ResearchReport) -> dict:
    return {"type": "house_view_updated", "report_id": r.report_id, "house_view": r.house_view_rows()}


def record(ctx, r: ResearchReport, tool: str, result: dict, extra_events: list[dict] | None = None) -> dict:
    """存結果、記 facts、附進度事件。"""
    r.results[tool] = result
    r.add_facts(tool, result)
    events = [e for e in [r.mark_progress(tool)] if e] + list(extra_events or [])
    out = dict(result)
    out["_events"] = events
    return out


# ---------------------------------------------------------------- 段落檢查（write_report_section、PATCH 共用）
def check_section_text(r: ResearchReport, facts_text: str, view_text: str) -> list[dict]:
    """寫入前檢查：數字追溯（R-RS01）、引用 ID 存在（R-RS02／R-RS09）。價位預測、確定性用語、觀點變更等交給 check_research。"""
    from ..wealth.numbers import untraced_numbers
    problems = []
    for raw in untraced_numbers(f"{facts_text}\n{view_text}", r.fact_values):
        problems.append({"kind": "number", "rule_id": "R-RS01", "text": raw,
                         "message": f"數字「{raw}」在工具結果裡找不到；請改成工具算出來的值或刪掉"})
    for cid in cited_ids(facts_text):
        if not r.known_id(cid):
            problems.append({"kind": "source", "rule_id": "R-RS02", "text": cid,
                             "message": f"出處 {cid} 不存在；先用 get_news／get_macro／get_market_snapshot 取得資料再引用"})
    for cid in cited_ids(view_text):
        if not r.known_id(cid):
            problems.append({"kind": "source", "rule_id": "R-RS09", "text": cid,
                             "message": f"觀點區引用了不存在的事實 {cid}"})
    return problems


def apply_section(r: ResearchReport, section_id: str, facts_text: str | None, view_text: str | None, by: str) -> dict:
    if section_id not in WRITABLE:
        return {"status": "rejected", "section_id": section_id,
                "problems": [{"kind": "section", "rule_id": "", "text": section_id,
                              "message": f"月報沒有可寫的段落 {section_id}；可寫：{'、'.join(WRITABLE)}"}]}
    s = r.sections[section_id]
    ft = s.facts_text if facts_text is None else facts_text
    vt = s.view_text if view_text is None else view_text
    problems = check_section_text(r, ft, vt)
    s.check = {"ok": not problems, "problems": problems}
    if problems and by == "agent":
        return {"status": "rejected", "section_id": section_id, "problems": problems}
    s.facts_text, s.view_text, s.updated_by = ft, vt, by
    r.edits_since_check = True
    return {"status": "saved" if not problems else "saved_with_problems", "section_id": section_id, "problems": problems}


# ---------------------------------------------------------------- 觀點表（propose_house_view、PUT API 共用）
def apply_house_view(r: ResearchReport, views: list[dict], by: str) -> dict:
    """證據 ID 不存在 → 整批拒絕（T-HN-111）；變更但理由空白或證據 < 2 → 寫入但標 R-RS06 提醒（check_research 會擋）。"""
    unknown, bad_class = [], []
    parsed = []
    for v in views:
        ac = str(v.get("asset_class") or "").strip()
        if ac not in r.house_view:
            bad_class.append(ac)
            continue
        ev = [str(e).strip() for e in (v.get("evidence_ids") or []) if str(e).strip()]
        unknown += [e for e in ev if not r.known_id(e)]
        parsed.append((ac, view_label(v.get("view")), str(v.get("reason") or "").strip(), ev))
    if bad_class:
        raise BankError(f"沒有這個資產類別：{'、'.join(bad_class)}；可用：{'、'.join(r.house_view)}")
    if unknown:
        raise BankError(f"證據 ID 不存在：{'、'.join(dict.fromkeys(unknown))}；只能引用 get_news／get_macro／get_market_snapshot／detect_moves 給的 ID")
    for ac, label, reason, ev in parsed:
        row = r.house_view[ac]
        row.update(view=label, reason=reason, evidence_ids=ev, changed=label != row["prev"], updated_by=by)
    r.edits_since_check = True
    warnings = [{"asset_class": x["asset_class"], "rule_id": "R-RS06",
                 "message": f"{x['asset_class']} {x['prev']}→{x['view']}：觀點變更要有理由且至少 2 個證據（目前 {len(x['evidence_ids'])} 個）"}
                for x in r.house_view.values() if x["changed"] and (not x["reason"] or len(x["evidence_ids"]) < 2)]
    return {"status": "saved", "house_view": r.house_view_rows(), "warnings": warnings,
            "changed": [x["asset_class"] for x in r.house_view.values() if x["changed"]]}


# ---------------------------------------------------------------- 規則檢查
def run_check(r: ResearchReport, version: str = "advisor") -> dict:
    import datetime as dt
    policy = data_policy()
    result = calc_rules(r.rules_view(version), policy, version)
    result.setdefault("version", version)
    result.setdefault("checked_at", dt.datetime.now().isoformat(timespec="seconds"))
    if version == "advisor":
        result["round"] = len(r.checks) + 1
        r.checks.append(result)
        r.edits_since_check = False
        if result.get("block_count"):
            r.revision_round += 1
    return result


# ---------------------------------------------------------------- AI 審稿員（唯讀、不帶工具）
REVIEWER_TOOLS: tuple = ()


def rule_questions(view: dict, limits: dict | None = None) -> list[dict]:
    """規則產生的審稿題目（模型失敗時的退路；mock 審稿員也用這個）。"""
    qs: list[dict] = []
    hv = {r["asset_class"]: r for r in view.get("house_view", [])}
    macro = view.get("macro", [])
    cpi = next((m for m in macro if "CPI" in str(m.get("name", "")).upper()), None)
    bond = next((r for k, r in hv.items() if "債" in k and r.get("changed") and r.get("view") == "加碼"), None)
    if bond and cpi and float(cpi.get("latest") or 0) > float(cpi.get("previous") or 0):
        qs.append({"severity": "high", "section_id": "rs5_views",
                   "question": f"加碼{bond['asset_class']}的理由引用降息預期，但總經資料的{cpi['name']}仍高於前值，是否矛盾？",
                   "evidence": [{"label": f"{cpi['name']} 最新（{cpi['indicator_id']}）", "value": cpi.get("latest")},
                                {"label": "前值", "value": cpi.get("previous")}]})
    changed = [r for r in hv.values() if r.get("changed")]
    for r in changed:
        if bond is not None and r is bond and qs:
            continue
        qs.append({"severity": "medium" if qs else "high", "section_id": "rs5_views",
                   "question": f"{r['asset_class']}由{r['prev']}改為{r['view']}，引用的證據（{'、'.join(r.get('evidence_ids') or []) or '無'}）能否支持這個變更？是否有反向證據？",
                   "evidence": [{"label": e, "value": None} for e in (r.get("evidence_ids") or [])]})
    moves = view.get("moves", [])
    if moves:
        m = moves[0]
        qs.append({"severity": "medium", "section_id": "rs4_moves",
                   "question": f"{m.get('name')}本月的顯著變動，第 4 段寫的原因是否有新聞佐證？沒有的話是否應標「原因待觀察」？",
                   "evidence": [{"label": f"{m.get('name')} 本月報酬", "value": m.get("r_1m")}, {"label": "標準差倍數", "value": m.get("z")}]})
    qs.append({"severity": "low", "section_id": "rs2_market",
               "question": f"市場回顧引用的資料期間是否都以 {view.get('as_of')} 為基準日？年初至今與 1 年報酬是否對同一個基準日？",
               "evidence": []})
    lo, hi = (limits or {}).get("min", 3), (limits or {}).get("max", 6)
    if len(qs) < lo:
        qs.append({"severity": "low", "section_id": "rs7_talking",
                   "question": "理專面談重點是否可能被理解為對特定商品的推介？是否需要提醒依客戶風險屬性說明？", "evidence": []})
    qs = qs[:max(hi, 1)]
    for i, q in enumerate(qs, 1):
        q["question_id"] = f"Q{i}"
    return qs


def parse_questions(text: str, limits: dict) -> list[dict]:
    from ..credit.reviewer import parse_llm_questions
    qs = parse_llm_questions(text, {"review_questions": limits})
    valid = set(WRITABLE)
    for q in qs:
        if q.get("section_id") not in valid:
            q["section_id"] = "rs5_views"
    return qs


def run_review(r: ResearchReport) -> dict:
    from ..llm.gateway import get_gateway
    from ..workflows.research_report import reviewer_prompt
    policy = data_policy()
    limits = policy.get("review_questions") or {"min": 3, "max": 6}
    view = r.reviewer_view()
    source, model, fallback = "llm", "", ""
    try:
        resp = get_gateway().complete(reviewer_prompt(limits), [{"role": "user", "content": json.dumps(view, ensure_ascii=False)}],
                                      list(REVIEWER_TOOLS))
        model = f"{resp.provider} / {resp.model}"
        questions = parse_questions(resp.text, limits)
    except Exception as exc:  # noqa: BLE001 — 模型失敗或格式不合：改用規則題目（看得出來，標 source=rules）
        questions, source, fallback = rule_questions(view, limits), "rules", f"模型審稿沒有完成（{exc}），改用規則產生的題目"
    old = {q["question"]: q for q in r.review_questions}
    for q in questions:
        prev = old.get(q["question"]) or {}
        q["answer"], q["answered_at"], q["answered_by"] = prev.get("answer"), prev.get("answered_at"), prev.get("answered_by")
    r.review_questions = questions
    r.review_runs += 1
    return {"status": "reviewed", "run": r.review_runs, "source": source, "model": model, "fallback": fallback,
            "questions": questions, "high_count": sum(1 for q in questions if q["severity"] == "high")}


# ---------------------------------------------------------------- 客戶版與法遵（F-170）
def _plain(text: str, policy: dict) -> str:
    out = text
    for p in tuple(policy.get("internal_phrases") or ()) + INTERNAL_PHRASES:
        out = out.replace(p, "")
    for k, v in PLAIN_WORDS.items():
        if v not in out:
            out = out.replace(k, v)
    return out


def client_warnings() -> list[str]:
    """基金與投資警語：讀流程 C 的警語表（policy_compliance.json 的 required_warnings），讀不到用固定兩句。"""
    try:
        from ..compliance.store import get_store
        raw = get_store().policy.get("required_warnings") or {}
        items = raw.get("fund") if isinstance(raw, dict) else raw
        texts = [(w.get("text") if isinstance(w, dict) else str(w)) for w in (items or [])]
        texts = [t for t in texts if t]
        if texts:
            return texts
    except Exception:  # noqa: BLE001
        pass
    return list(CLIENT_WARNINGS)


def build_client(r: ResearchReport) -> dict:
    policy = data_policy()
    secs = []
    for sid in CLIENT_SECTIONS:
        s = r.sections[sid]
        if sid == "rs0_cover":
            secs.append({"section_id": sid, "title": "封面", "facts_text": "", "view_text": f"{r.title}（客戶版）　資料基準日 {r.as_of}"})
        elif sid == "rs2_market":   # 簡化：只留事實區前兩句
            sents = [x for x in re.split(r"(?<=。)", s.facts_text) if x.strip()][:2]
            secs.append({"section_id": sid, "title": s.title, "facts_text": _plain("".join(sents), policy), "view_text": ""})
        elif sid == "rs5_views":    # 只有觀點與一句理由
            lines = [f"{x['asset_class']}：{x['view']}" + (f"。{x['reason'].split('。')[0]}" if x.get("reason") else "")
                     for x in r.house_view_rows()]
            secs.append({"section_id": sid, "title": s.title, "facts_text": "", "view_text": _plain("。\n".join(lines) + "。", policy)})
        elif sid == "rs9_appendix":
            secs.append({"section_id": sid, "title": s.title, "facts_text": "",
                         "view_text": "\n".join(s.generated.get("disclaimers", []) + client_warnings())})
        else:
            secs.append({"section_id": sid, "title": s.title, "facts_text": _plain(s.facts_text, policy),
                         "view_text": _plain(s.view_text, policy)})
    discl = r.sections["rs9_appendix"].generated.get("disclaimers", []) + client_warnings()
    return {"sections": secs, "disclaimers": discl, "warnings": client_warnings(), "generated_at": now_text(), "revision": 1}


def client_pages(client: dict) -> list[str]:
    parts = []
    for s in client["sections"]:
        body = "\n".join(x for x in (s.get("facts_text"), s.get("view_text")) if x)
        parts.append(f"{s['title']}\n{body}")
    return ["\n\n".join(parts)]


MOCK_REVISION = "（法遵修訂）本報告內容為一般市場資訊，非針對個別客戶之投資建議；投資前請依自身風險屬性審慎評估。"


def send_to_compliance(r: ResearchReport) -> dict:
    """送流程 C 的共用法遵關卡（F-122）。C 不在或出錯時回固定 mock 結果（修改後同意＋修訂稿），demo 不會卡住。"""
    title = f"{r.report_id} {r.title}（客戶版）"
    try:
        from ..compliance.store import get_store
        case = get_store().create_case(title, "other", RESEARCH_DEPT, "研究報告（客戶版）", pages=client_pages(r.client),
                                       source_workflow="research_report")
        return {"case_id": case.case_id, "status": case.status, "conclusion": None, "conclusion_label": "",
                "source": "compliance", "sent_at": now_text()}
    except Exception as exc:  # noqa: BLE001 — ImportError（C 沒合併）或 C 出錯
        return {"case_id": f"CP-MOCK-{r.report_id}", "status": "signed", "conclusion": "conditional",
                "conclusion_label": "修改後同意", "source": "mock", "sent_at": now_text(),
                "note": f"流程 C 不可用（{type(exc).__name__}），用固定結果：修改後同意", "revision_text": MOCK_REVISION}


def sync_compliance(r: ResearchReport) -> dict | None:
    """讀流程 C 的案件狀態；核決後記下結論，修改後同意時客戶版換成法遵的修訂稿。"""
    if not r.client:
        return None
    comp = r.client.setdefault("compliance", {})
    if comp.get("source") == "mock":
        if comp.get("revision_text") and r.client.get("revision", 1) == 1:
            r.client["sections"][-1]["view_text"] += "\n" + comp["revision_text"]
            r.client["revision"] = 2
            r.client["revised_by_compliance"] = True
        return comp
    try:
        from ..compliance.store import get_store
        case = get_store().case(comp["case_id"])
    except Exception:  # noqa: BLE001
        return comp
    comp["status"] = case.status
    if case.status == "signed":
        chosen = case.opinion.chosen or case.opinion.suggested
        from ..compliance.types import CONCLUSION_LABEL
        comp.update(conclusion=chosen, conclusion_label=CONCLUSION_LABEL.get(chosen or "", ""), signed_by=case.opinion.signed_by,
                    signed_at=case.opinion.signed_at)
        if chosen == "conditional" and len(case.versions) > 1 and not r.client.get("revised_by_compliance"):
            r.client["pages"] = list(case.current().pages)
            r.client["revision"] = case.current().no
            r.client["revised_by_compliance"] = True
    return comp
