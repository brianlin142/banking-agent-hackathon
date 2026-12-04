"""替身：名單篩選（R-MK01～03、05 剔除；R-MK06 限通路；R-MK09 超過上限排隊）。"""
from __future__ import annotations

PRODUCT_RR = {"WP-004": 2}
LOCKED = {"R-MK01", "R-MK02", "R-MK03"}


def _mask(name: str) -> str:
    base = name.replace("（虛構）", "")
    return base[0] + "○" + base[-1] if len(base) >= 3 else base[0] + "○"


def screen_audience(store, customer_ids: list[str], product_id: str, manual_adds: dict | None = None) -> dict:
    manual_adds = manual_adds or {}
    rr = PRODUCT_RR.get(product_id, 2)
    limits = store.policy["risk_limits"]
    checks = [
        ("R-MK01", "拒絕行銷", lambda c: c["opt_out"]),
        ("R-MK02", "風險屬性不適合", lambda c: limits.get(c["risk_profile"], 0) < rr),
        ("R-MK03", "KYC 過期", lambda c: c["kyc_expiry"] < store.as_of),
        ("R-MK05", "近 30 天已行銷 2 次", lambda c: len(c["last_contacts"]) >= store.policy["max_contacts_30d"]),
    ]
    remaining = [store.customer(i) for i in customer_ids]
    funnel, excluded = [], []
    for rule_id, label, hit in checks:
        out = [c for c in remaining if hit(c) and not (rule_id not in LOCKED and c["customer_id"] in manual_adds)]
        excluded += [{"customer_id": c["customer_id"], "name": _mask(c["name"]), "rule_id": rule_id, "reason": label,
                      "overridable": rule_id not in LOCKED} for c in out]
        remaining = [c for c in remaining if c not in out]
        funnel.append({"rule_id": rule_id, "label": label, "removed": len(out), "remaining": len(remaining)})
    cap = store.policy["max_leads_per_advisor"]
    by_adv: dict[str, int] = {}
    final, queued = [], []
    for c in remaining:
        if by_adv.get(c["advisor_id"], 0) >= cap:
            queued.append(c["customer_id"])
            continue
        by_adv[c["advisor_id"]] = by_adv.get(c["advisor_id"], 0) + 1
        ch = ["advisor"] if not c["marketing_consent"] else list(c["channels"])
        final.append({"customer_id": c["customer_id"], "name": _mask(c["name"]), "segment": c["segment"],
                      "advisor_id": c["advisor_id"], "channels": ch, "manual": c["customer_id"] in manual_adds})
    funnel.append({"rule_id": "R-MK09", "label": "理專名單上限（排到下一波）", "removed": len(queued), "remaining": len(final)})
    return {"start": len(customer_ids), "funnel": funnel, "final": final, "final_count": len(final),
            "excluded": excluded, "kyc_update": [e["customer_id"] for e in excluded if e["rule_id"] == "R-MK03"],
            "by_advisor": by_adv, "queued": queued}
