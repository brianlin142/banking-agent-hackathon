"""替身：商機卡（只做 OP-01、OP-02）。"""
from __future__ import annotations

from .segment import build_segment

OP01 = [{"field": "td_maturity_month", "op": "in", "value": ["2027-01", "2027-02"]},
        {"field": "cash_ratio", "op": ">", "value": 0.4}]


def suggest_opportunities(store) -> list[dict]:
    n1 = build_segment(store, OP01)["count"]
    n2 = sum(1 for c in store.customers() if store.as_of <= c["kyc_expiry"] <= "2026-12-30")
    return [{"opportunity_id": "OP-01", "title": f"{n1} 位客戶 1～2 月定存到期", "count": n1, "product_ids": ["WP-004"],
             "why": f"未來 60 天定存到期、現金比例超過 40% 的客戶有 {n1} 位", "conditions": OP01},
            {"opportunity_id": "OP-02", "title": f"{n2} 位客戶 KYC 即將到期", "count": n2, "product_ids": [],
             "why": "邀約更新 KYC，不推商品", "conditions": []}]
