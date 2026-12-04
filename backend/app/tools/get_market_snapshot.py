"""流程 E：市場快照（F-162，純程式）。13 條指數與匯率的 1M／3M／YTD／1Y 報酬、1 年波動、最大回撤、本月排名；
計算在 app.research.snapshot（E1，沿用 wealth.analytics）。這裡補每個數字的證據 ID（D-<指數>-1M…），寫作時當出處。"""
from __future__ import annotations

from . import research_workbench as rw
from .registry import Tool, ToolContext

METRICS = {"1M": "r_1m", "3M": "r_3m", "YTD": "r_ytd", "1Y": "r_1y"}


def handler(args: dict, ctx: ToolContext) -> dict:
    r = rw.report_of(ctx)
    snap = rw.calc_snapshot(r.as_of)
    for row in snap.get("indices", []):
        rid = row.get("index_id") or row.get("series_id") or row.get("id")
        row.setdefault("data_ids", {m: f"D-{rid}-{m}" for m, k in METRICS.items() if k in row})
        row.setdefault("data_id", f"D-{rid}")
    snap.setdefault("as_of", r.as_of)
    return rw.record(ctx, r, "get_market_snapshot", snap, [rw.section_event(r, ["rs2_market"])])


def summarize(res: dict) -> str:
    return f"{len(res.get('indices', []))} 條指數，基準日 {res.get('as_of')}"


TOOL = Tool(
    name="get_market_snapshot",
    description="【流程 E 投研】市場快照（純程式計算）：13 條指數與匯率的 1 個月、3 個月、年初至今、1 年報酬，1 年波動、最大回撤、本月排名。"
                "每個數字有證據 ID（data_ids，例如 D-GL_IG-1M），寫事實句時用 [D-GL_IG-1M] 標出處。",
    input_schema={"type": "object", "properties": {}},
    requires_confirmation=False, handler=handler, summarize=summarize,
)
