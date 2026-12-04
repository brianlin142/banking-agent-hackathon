"""替身：客群條件 → 人數與輪廓。"""
from __future__ import annotations

FIELDS = {"age", "segment", "aum", "cash_ratio", "td_maturity_month", "risk_profile"}
OPS = {"==", "!=", ">", ">=", "<", "<=", "between", "in"}


def _value(c: dict, field: str):
    if field == "td_maturity_month":
        return [t["month"] for t in c.get("td_maturities") or []]
    return c.get(field)


def _match(c: dict, cond: dict) -> bool:
    v, op, want = _value(c, cond["field"]), cond["op"], cond["value"]
    vals = v if isinstance(v, list) else [v]
    for x in vals:
        if x is None:
            continue
        if (op == "==" and x == want) or (op == "!=" and x != want) or (op == ">" and x > want) \
                or (op == ">=" and x >= want) or (op == "<" and x < want) or (op == "<=" and x <= want) \
                or (op == "between" and want[0] <= x <= want[1]) or (op == "in" and x in want):
            return True
    return False


def build_segment(store, conditions: list[dict]) -> dict:
    for cond in conditions:
        if cond.get("field") not in FIELDS:
            raise ValueError(f"不支援的欄位：{cond.get('field')}")
        if cond.get("op") not in OPS:
            raise ValueError(f"不支援的運算子：{cond.get('op')}")
    rows = [c for c in store.customers() if all(_match(c, k) for k in conditions)]
    ages = {"35-49": sum(1 for c in rows if c["age"] < 50), "50-64": sum(1 for c in rows if 50 <= c["age"] < 65),
            "65+": sum(1 for c in rows if c["age"] >= 65)}
    risk: dict[str, int] = {}
    for c in rows:
        risk[c["risk_profile"]] = risk.get(c["risk_profile"], 0) + 1
    return {"conditions": conditions, "count": len(rows), "customer_ids": [c["customer_id"] for c in rows],
            "profile": {"age": ages, "risk_profile": risk}}
