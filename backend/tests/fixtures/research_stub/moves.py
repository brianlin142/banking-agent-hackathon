"""替身：顯著變動（本月報酬超過過去 60 個月 2σ）。"""
from __future__ import annotations

import statistics

from .snapshot import NAMES, market_data


def detect_moves(as_of: str | None = None, policy: dict | None = None) -> dict:
    policy = policy or {}
    sigma, lookback = policy.get("move_sigma", 2), policy.get("lookback_months", 60)
    d = market_data()
    moves = []
    for sid, rs in d["series"].items():
        hist = rs[-lookback - 1:-1]
        mean, sd = statistics.mean(hist), statistics.pstdev(hist)
        z = (rs[-1] - mean) / sd if sd else 0.0
        if abs(z) >= sigma:
            moves.append({"index_id": sid, "name": NAMES.get(sid, sid), "r_1m": round(rs[-1], 4), "z": round(z, 2),
                          "direction": "up" if z > 0 else "down"})
    moves.sort(key=lambda m: -abs(m["z"]))
    for i, m in enumerate(moves, 1):
        m["move_id"] = f"MV-{i:02d}"
    return {"as_of": as_of or "2026-11-30", "sigma": sigma, "lookback_months": lookback, "moves": moves, "signals": []}
