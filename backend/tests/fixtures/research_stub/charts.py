"""替身：圖表規格（前端用 SVG 畫）。"""
from __future__ import annotations


def make_chart(kind: str, *, snapshot: dict | None = None, moves: dict | None = None, macro: list | None = None,
               as_of: str | None = None) -> dict:
    as_of = as_of or "2026-11-30"
    if kind == "returns_bar":
        rows = (snapshot or {}).get("indices", [])
        data = [{"label": r["name"], "values": {"1M": r["r_1m"], "YTD": r["r_ytd"]}} for r in rows]
        title, ctype = "13 條指數 1 個月與年初至今報酬", "bar"
    elif kind == "moves_bar":
        data = [{"label": m["name"], "value": m["z"]} for m in (moves or {}).get("moves", [])]
        title, ctype = "顯著變動（標準差倍數）", "bar"
    elif kind == "macro_bar":
        data = [{"label": m["name"], "values": {"最新": m["latest"], "前值": m["previous"]}} for m in (macro or [])]
        title, ctype = "總經數據最新值與前值", "bar"
    else:
        raise ValueError(f"不認得的圖表種類：{kind}（可用 returns_bar、moves_bar、macro_bar）")
    return {"kind": kind, "type": ctype, "title": title, "data": data, "source": "示範市場資料（模擬）", "as_of": as_of}
