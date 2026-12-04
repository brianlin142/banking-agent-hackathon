"""替身：行銷資料 store（固定種子產生 200 位虛構客戶；W001～W010 沿用 data/wealth 的 ID）。"""
from __future__ import annotations

import copy
import random

AS_OF = "2026-11-30"
ADVISORS = [{"advisor_id": f"A00{i}", "name": n} for i, n in
            enumerate(["周理專（虛構）", "吳理專（虛構）", "鄭理專（虛構）", "王理專（虛構）", "馮理專（虛構）", "陳理專（虛構）"], start=1)]
POLICY = {"max_contacts_30d": 2, "max_leads_per_advisor": 40, "elderly_age": 65, "sms_max_chars": 70,
          "min_history_samples": 100, "contact_days": 14,
          "opt_out_text": {"sms": "拒收請回覆N", "line": "不想再收到行銷訊息，請於選單點選「拒收行銷訊息」",
                           "edm": "如不願再收到本行行銷郵件，請點選信末「取消訂閱」"},
          "risk_limits": {"極保守": 1, "保守": 2, "穩健": 4, "積極": 5}}
SURNAMES = "王林陳張李黃吳劉蔡楊許鄭謝郭洪曾"
SEGMENTS = ["SG01", "SG02", "SG03", "SG04"]
CAMPAIGNS = [
    {"campaign_id": "MK-001", "name": "年底定存到期・穩健配置", "tag": "年底定存", "product_id": "WP-004",
     "objective": "轉配置", "budget": 180000, "period_start": "2026-12-07", "period_end": "2027-01-31",
     "channels": ["advisor_script", "line", "sms", "edm"], "status": "planning", "owner": "蔡企劃（虛構）",
     "opportunity_id": "OP-01",
     "segment_conditions": [{"field": "age", "op": "between", "value": [35, 64]},
                            {"field": "td_maturity_month", "op": "in", "value": ["2027-01", "2027-02"]},
                            {"field": "cash_ratio", "op": ">", "value": 0.4}]},
    {"campaign_id": "MK-002", "name": "KYC 更新邀約", "tag": "KYC 更新", "product_id": "", "objective": "邀約更新 KYC",
     "budget": 50000, "period_start": "2026-10-01", "period_end": "2026-11-15", "channels": ["advisor_script"],
     "status": "dispatched", "owner": "蔡企劃（虛構）"},
]


def _customers() -> list[dict]:
    rnd = random.Random(20261204)
    out = []
    for i in range(200):
        cid = f"W{i + 1:03d}" if i < 10 else f"M{i - 9:04d}"
        age = rnd.randint(28, 78)
        months = rnd.choice(["2027-01", "2027-02", "2027-03", "2027-05", None])
        out.append({
            "customer_id": cid, "name": f"{rnd.choice(SURNAMES)}{rnd.choice('建美志淑俊雅')}{rnd.choice('民華明芬傑琪')}（虛構）",
            "age": age, "segment": rnd.choice(SEGMENTS), "advisor_id": "A001" if i < 10 else rnd.choice([a["advisor_id"] for a in ADVISORS]),
            "aum": rnd.randint(30, 900) * 10000, "cash_ratio": round(rnd.uniform(0.1, 0.9), 2),
            "td_maturities": [{"month": months, "amount": rnd.randint(20, 300) * 10000}] if months else [],
            "risk_profile": rnd.choice(["極保守", "保守", "穩健", "穩健", "積極"]),
            "kyc_expiry": "2026-09-30" if rnd.random() < 0.08 else "2027-06-30",
            "marketing_consent": rnd.random() > 0.1, "opt_out": rnd.random() < 0.1,
            "channels": ["advisor", "line", "sms", "edm"],
            "last_contacts": ([{"date": "2026-11-10", "channel": "sms", "campaign": "MK-000"},
                               {"date": "2026-11-20", "channel": "line", "campaign": "MK-000"}] if rnd.random() < 0.12 else []),
        })
    # W003 是劇本主角：一定進最終名單（周理專的客戶）
    out[2].update({"name": "林美華（虛構）", "age": 45, "cash_ratio": 0.55, "risk_profile": "保守", "opt_out": False,
                   "marketing_consent": True, "kyc_expiry": "2027-08-01", "last_contacts": [],
                   "td_maturities": [{"month": "2027-01", "amount": 600000}]})
    return out


class MarketingStore:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.as_of = AS_OF
        self.policy = copy.deepcopy(POLICY)
        self._customers = _customers()
        self._campaigns = copy.deepcopy(CAMPAIGNS)

    def customers(self) -> list[dict]:
        return self._customers

    def customer(self, cid: str) -> dict:
        for c in self._customers:
            if c["customer_id"] == cid:
                return c
        raise KeyError(cid)

    def campaigns(self) -> list[dict]:
        return self._campaigns

    def campaign(self, cid: str) -> dict:
        for c in self._campaigns:
            if c["campaign_id"] == cid:
                return c
        raise KeyError(cid)

    def create_campaign(self, data: dict) -> dict:
        n = max(int(c["campaign_id"].split("-")[1]) for c in self._campaigns) + 1
        c = {"status": "planning", "channels": ["advisor_script", "line", "sms", "edm"], **data,
             "campaign_id": f"MK-{n:03d}"}
        self._campaigns.append(c)
        return c

    def advisors(self) -> list[dict]:
        return ADVISORS

    def set_opt_out(self, cid: str, value: bool = True) -> dict:
        c = self.customer(cid)
        c["opt_out"] = bool(value)
        return c


_STORE: MarketingStore | None = None


def get_store() -> MarketingStore:
    global _STORE
    if _STORE is None:
        _STORE = MarketingStore()
    return _STORE
