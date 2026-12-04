"""替身：投研資料（讀本資料夾的 data/*.json）。"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).parent / "data"


def _items(name: str):
    raw = json.loads((DATA / name).read_text(encoding="utf-8"))
    return raw.get("items", raw) if isinstance(raw, dict) else raw


class ResearchStore:
    as_of = "2026-11-30"

    def __init__(self):
        self.policy = json.loads((DATA / "policy_research.json").read_text(encoding="utf-8"))

    def news(self) -> list[dict]:
        return _items("news.json")

    def macro(self) -> list[dict]:
        return _items("macro.json")

    def house_view_prev(self) -> dict:
        return json.loads((DATA / "house_view_prev.json").read_text(encoding="utf-8"))

    def reports(self) -> list[dict]:
        return _items("reports.json")


@lru_cache(maxsize=1)
def get_research_store() -> ResearchStore:
    return ResearchStore()
