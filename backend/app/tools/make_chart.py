"""流程 E：圖表規格（F-165，純程式）。圖表的資料來自工具結果；前端用 SVG 畫。圖表 ID（CH-xx）也是證據，可以被引用。
規格由 app.research.charts（E1）產生。"""
from __future__ import annotations

from ..bank.store import BankError
from . import research_workbench as rw
from .registry import Tool, ToolContext


def handler(args: dict, ctx: ToolContext) -> dict:
    r = rw.report_of(ctx)
    kind = str(args.get("kind") or "").strip()
    if not kind:
        raise BankError("要給 kind（例如 returns_bar、moves_bar、macro_bar）")
    snap = r.results.get("get_market_snapshot")
    if snap is None:
        raise BankError("先呼叫 get_market_snapshot，圖表的數字要來自程式計算")
    try:
        spec = rw.calc_chart(kind, snapshot=snap, moves=r.results.get("detect_moves"),
                             macro=(r.results.get("get_macro") or {}).get("indicators"), as_of=r.as_of)
    except ValueError as exc:
        raise BankError(str(exc)) from exc
    spec = dict(spec)
    spec["chart_id"] = f"CH-{len(r.charts) + 1:02d}"
    spec.setdefault("as_of", r.as_of)
    r.charts = [c for c in r.charts if c.get("kind") != kind] + [spec]
    return rw.record(ctx, r, "make_chart", spec, [rw.section_event(r, ["rs2_market", "rs3_macro"])])


def summarize(res: dict) -> str:
    return f"{res.get('chart_id')} {res.get('title', '')}"


TOOL = Tool(
    name="make_chart",
    description="【流程 E 投研】產生圖表規格（純程式；前端畫 SVG）：kind＝returns_bar（13 條指數 1M／YTD 報酬長條）、moves_bar（顯著變動）、macro_bar（總經最新值與前值）。回傳 chart_id（CH-xx）可當出處。",
    input_schema={"type": "object", "properties": {"kind": {"type": "string"}}, "required": ["kind"]},
    requires_confirmation=False, handler=handler, summarize=summarize,
)
