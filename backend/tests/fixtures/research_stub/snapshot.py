"""替身：市場快照（13 條指數；沿用 wealth.analytics.performance）。"""
from __future__ import annotations

import json
import math

from app.config import REPO_ROOT

NAMES = {"TWD_MM": "示範台幣貨幣市場", "USD_MM": "示範美元貨幣市場", "GL_GOV": "示範全球公債", "GL_IG": "示範全球投資等級債",
         "GL_HY": "示範全球非投資等級債", "EM_BOND": "示範新興市場債", "GL_EQ": "示範全球股票", "US_EQ": "示範美國股票",
         "TW_EQ": "示範台灣股票", "EM_SINGLE": "示範新興市場股票", "TECH": "示範全球科技股", "GOLD": "示範黃金",
         "MULTI": "示範多重資產"}


def market_data() -> dict:
    return json.loads((REPO_ROOT / "data" / "wealth" / "market_monthly.json").read_text(encoding="utf-8"))


def _cum(rs):
    return round(math.prod(1 + r for r in rs) - 1, 4)


def market_snapshot(as_of: str | None = None) -> dict:
    from app.wealth.analytics import performance
    d = market_data()
    months = d["months"]
    ytd_n = sum(1 for m in months if m.startswith(months[-1][:4]))
    rows = []
    for sid, rs in d["series"].items():
        perf = performance(rs[-12:])
        rows.append({"index_id": sid, "name": NAMES.get(sid, sid), "r_1m": round(rs[-1], 4), "r_3m": _cum(rs[-3:]),
                     "r_ytd": _cum(rs[-ytd_n:]), "r_1y": _cum(rs[-12:]), "vol_1y": round(perf["annual_volatility"], 4),
                     "max_dd_1y": round(perf["max_drawdown"], 4)})
    for i, r in enumerate(sorted(rows, key=lambda r: -r["r_1m"]), 1):
        r["rank_1m"] = i
    return {"as_of": as_of or "2026-11-30", "month": months[-1], "indices": rows, "source": "data/wealth/market_monthly.json（模擬）"}
