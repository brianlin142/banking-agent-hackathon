"""引用檢查（F-13、T-HN-013）：找出回覆中的 [KB-xx-yy]，對照這一輪實際搜到的段落。"""
from __future__ import annotations

import re

CITATION_ID = re.compile(r"KB-\d{2}-\d{2}")
_BRACKET = re.compile(r"\[([^\[\]]*?)\]")


def find_citations(text: str) -> list[str]:
    """方括號裡的引用 ID（一個括號可以有好幾個，例如 [KB-01-02, KB-02-01]），去重、依出現順序。"""
    found: dict[str, None] = {}
    for group in _BRACKET.findall(text or ""):
        for cid in CITATION_ID.findall(group):
            found.setdefault(cid, None)
    return list(found)


def validate_citations(text: str, known: dict[str, dict]) -> list[dict]:
    """known：這一輪搜到的段落（id → 段落資料）。不在裡面的引用標成無效。"""
    return [{"id": cid, "valid": cid in known, "passage": known.get(cid)} for cid in find_citations(text)]
