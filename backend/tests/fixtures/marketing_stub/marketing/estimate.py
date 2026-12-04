"""替身：成效預估（歷史回應率 × 人數）。"""
from __future__ import annotations

RATES = {"advisor_script": (0.25, 0.06, 600), "line": (0.12, 0.02, 3), "sms": (0.05, 0.01, 2), "edm": (0.03, 0.005, 1)}
TICKET = 800000


def estimate_campaign(store, screen: dict, channels: list[str], product_id: str, budget: int | None = None) -> dict:
    reach = int(screen.get("final_count", 0))
    rr = max(RATES[c][0] for c in channels if c in RATES)
    cr = max(RATES[c][1] for c in channels if c in RATES)
    responses, conversions = round(reach * rr), round(reach * cr)
    cost = sum(RATES[c][2] * reach for c in channels if c in RATES)
    new_assets = conversions * TICKET
    return {"reach": reach, "response_rate": rr, "responses": responses, "conversion_rate": cr,
            "conversions": conversions, "new_assets": new_assets, "budget": budget, "cost": cost,
            "roi": round(new_assets * 0.01 / cost, 2) if cost else None, "low_sample": False,
            "method": [{"item": "預估回應", "formula": "觸及人數 × 歷史回應率"}]}
