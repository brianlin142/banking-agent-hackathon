"""替身：R-RS01～R-RS10（純程式；E1 的 rules.py 是正本）。輸入是 research_workbench.ResearchReport.rules_view()。"""
from __future__ import annotations

import re

from app.wealth.numbers import extract_numbers, untraced_numbers

ID_RE = re.compile(r"[A-Z]{1,3}-[A-Za-z0-9_]+(?:-[A-Za-z0-9_]+)*")
BRACKET = re.compile(r"\[([^\[\]]+)\]")
TITLES = {"R-RS01": "數字可追溯", "R-RS02": "事實有出處", "R-RS03": "資料日期與基準日", "R-RS04": "不做價位預測",
          "R-RS05": "不用確定性用語", "R-RS06": "觀點變更有理由與證據", "R-RS07": "商品適合度", "R-RS08": "必要聲明",
          "R-RS09": "觀點區不引入新事實", "R-RS10": "客戶版用語"}
SEVERITY = {k: "BLOCK" for k in TITLES} | {"R-RS10": "WARN", "R-RS07": "WARN"}


def _ids(text: str) -> list[str]:
    return [i for g in BRACKET.findall(text or "") for i in ID_RE.findall(g)]


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"[。！？\n]", text or "") if len(s.strip()) >= 6]


def check_research(view: dict, policy: dict | None = None, version: str = "advisor") -> dict:
    policy = policy or {}
    secs = view.get("sections", [])
    known = view.get("fact_ids", {})
    facts = view.get("fact_values", [])
    fails: dict[str, list[dict]] = {k: [] for k in TITLES}
    for s in secs:
        sid, ft, vt = s["section_id"], s.get("facts_text", ""), s.get("view_text", "")
        for raw in untraced_numbers(ft + "\n" + vt, facts):
            fails["R-RS01"].append({"section_id": sid, "text": raw})
        for sent in _sentences(ft):
            if not _ids(sent):
                fails["R-RS02"].append({"section_id": sid, "text": sent[:40]})
        for i in _ids(ft):
            if i not in known and not i.startswith("KB-"):
                fails["R-RS02"].append({"section_id": sid, "text": i})
            elif str(known.get(i, {}).get("date") or "") > str(view.get("as_of")):
                fails["R-RS03"].append({"section_id": sid, "text": i})
        for p in policy.get("forecast_patterns", []):
            if p in ft + vt:
                fails["R-RS04"].append({"section_id": sid, "text": p})
        for p in policy.get("certainty_phrases", []):
            if p in ft + vt:
                fails["R-RS05"].append({"section_id": sid, "text": p})
        for i in _ids(vt):
            if i not in known and not i.startswith("KB-"):
                fails["R-RS09"].append({"section_id": sid, "text": i})
        shown = {round(abs(n["value"]), 6) for n in extract_numbers(ft)}
        for n in extract_numbers(vt):
            if round(abs(n["value"]), 6) not in shown:
                fails["R-RS09"].append({"section_id": sid, "text": n["raw"]})
        if version == "client":
            for p in policy.get("internal_phrases", []):
                if p in ft + vt:
                    fails["R-RS10"].append({"section_id": sid, "text": p})
            if sid == "rs7_talking":
                fails["R-RS10"].append({"section_id": sid, "text": "客戶版不能有理專面談重點"})
    for row in view.get("house_view", []):
        if row.get("changed") and (not str(row.get("reason") or "").strip() or len(row.get("evidence_ids") or []) < 2):
            fails["R-RS06"].append({"asset_class": row["asset_class"], "text": f"{row.get('prev')}→{row.get('view')}",
                                    "evidence_count": len(row.get("evidence_ids") or [])})
    text_all = "\n".join(view.get("disclaimers", []))
    for d in policy.get("required_disclaimers", []):
        t = d["text"] if isinstance(d, dict) else str(d)
        if t not in text_all:
            fails["R-RS08"].append({"text": t[:30]})
    results = []
    for rid, items in fails.items():
        fail = bool(items)
        results.append({"rule_id": rid, "title": TITLES[rid], "severity": SEVERITY[rid], "status": "fail" if fail else "pass",
                        "message": (f"{TITLES[rid]}：{len(items)} 處不符" if fail else f"{TITLES[rid]}：通過"),
                        "evidence": {"items": items}})
    blocks = [r["rule_id"] for r in results if r["status"] == "fail" and r["severity"] == "BLOCK"]
    warns = [r["rule_id"] for r in results if r["status"] == "fail" and r["severity"] == "WARN"]
    return {"version": version, "results": results, "block_count": len(blocks), "warn_count": len(warns),
            "blocks": blocks, "warns": warns}
