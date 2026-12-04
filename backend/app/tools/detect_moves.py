"""流程 E：顯著變動（F-163，純程式）：本月報酬超過過去 60 個月 2σ（工程預設，policy_research.json）＋組合訊號。
計算在 app.research.moves（E1）。"""
from __future__ import annotations

from . import research_workbench as rw
from .registry import Tool, ToolContext


def handler(args: dict, ctx: ToolContext) -> dict:
    r = rw.report_of(ctx)
    res = rw.calc_moves(r.as_of, rw.data_policy())
    for i, m in enumerate(res.get("moves", []), 1):
        m.setdefault("move_id", f"MV-{i:02d}")
    return rw.record(ctx, r, "detect_moves", res, [rw.section_event(r, ["rs4_moves"])])


def summarize(res: dict) -> str:
    moves = res.get("moves", [])
    return f"{len(moves)} 個顯著變動" + ("：" + "、".join(f"{m.get('name')}（{m.get('z')}σ）" for m in moves[:3]) if moves else "")


TOOL = Tool(
    name="detect_moves",
    description="【流程 E 投研】顯著變動偵測（純程式）：本月報酬超過該指數過去 60 個月月報酬 2 個標準差的列為顯著變動（move_id MV-xx），另有股債同跌、匯率大幅變動等組合訊號。",
    input_schema={"type": "object", "properties": {}},
    requires_confirmation=False, handler=handler, summarize=summarize,
)
