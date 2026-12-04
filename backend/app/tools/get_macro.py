"""流程 E：總經數據查詢（F-164）。虛構總經（data/research/macro.json），每項有 ID（MC-xx）當出處。"""
from __future__ import annotations

from . import research_workbench as rw
from .registry import Tool, ToolContext


def handler(args: dict, ctx: ToolContext) -> dict:
    r = rw.report_of(ctx)
    ids = set(args.get("indicator_ids") or [])
    rows = [m for m in rw.data_macro() if (not ids or m.get("indicator_id") in ids)
            and str(m.get("released_on") or m.get("date") or "") <= r.as_of]
    for m in rows:
        if isinstance(m.get("latest"), (int, float)) and isinstance(m.get("previous"), (int, float)):
            m.setdefault("change", round(m["latest"] - m["previous"], 4))
    res = {"as_of": r.as_of, "indicators": rows}
    return rw.record(ctx, r, "get_macro", res, [rw.section_event(r, ["rs3_macro"])])


def summarize(res: dict) -> str:
    return f"{len(res['indicators'])} 項總經數據"


TOOL = Tool(
    name="get_macro",
    description="【流程 E 投研】查虛構總經數據（indicator_id 如 MC-01：示範美國 CPI 年增率、示範政策利率、示範台灣出口年增率…）：最新值、前值、變動、公布日。寫事實句時用 [MC-01] 標出處。",
    input_schema={"type": "object", "properties": {"indicator_ids": {"type": "array", "items": {"type": "string"}}}},
    requires_confirmation=False, handler=handler, summarize=summarize,
)
