"""記憶體索引：BM25（中文二字詞＋英數詞）與代碼精確比對。"""
from __future__ import annotations

import math
from collections import Counter

from .chunker import Passage
from .text import tokenize

BM25_K1 = 1.5   # 工程預設
BM25_B = 0.75   # 工程預設


class BM25Index:
    def __init__(self, passages: list[Passage]):
        self.ids = [p.id for p in passages]
        self.pos = {pid: i for i, pid in enumerate(self.ids)}
        self.tf: list[Counter[str]] = [Counter(tokenize(p.text_index)) for p in passages]
        self.lengths = [sum(c.values()) for c in self.tf]
        self.avg_len = (sum(self.lengths) / len(self.lengths)) if self.lengths else 0.0
        self.df: Counter[str] = Counter()
        for counts in self.tf:
            self.df.update(counts.keys())
        self.n = len(passages)

    def idf(self, term: str) -> float:
        """BM25 的 idf（+1 平滑，永遠為正）；沒出現過的詞 idf 最高。"""
        df = self.df.get(term, 0)
        return math.log((self.n - df + 0.5) / (df + 0.5) + 1.0)

    def contains(self, passage_id: str, term: str) -> bool:
        return term in self.tf[self.pos[passage_id]]

    def search(self, terms: list[str], allowed: set[str] | None = None, limit: int = 20) -> list[tuple[str, float]]:
        scored: list[tuple[str, float]] = []
        for i, pid in enumerate(self.ids):
            if allowed is not None and pid not in allowed:
                continue
            counts, length = self.tf[i], self.lengths[i]
            score = 0.0
            for term in terms:
                f = counts.get(term, 0)
                if f:
                    norm = f + BM25_K1 * (1 - BM25_B + BM25_B * length / (self.avg_len or 1))
                    score += self.idf(term) * f * (BM25_K1 + 1) / norm
            if score > 0:
                scored.append((pid, score))
        scored.sort(key=lambda x: (-x[1], self.pos[x[0]]))
        return scored[:limit]


class CodeIndex:
    def __init__(self, passages: list[Passage]):
        self.order = {p.id: i for i, p in enumerate(passages)}
        self.by_code: dict[str, list[str]] = {}
        for p in passages:
            for code in p.codes:
                self.by_code.setdefault(code, []).append(p.id)

    def search(self, codes: list[str], allowed: set[str] | None = None, limit: int = 10) -> list[str]:
        hits: Counter[str] = Counter()
        for code in codes:
            for pid in self.by_code.get(code, []):
                if allowed is None or pid in allowed:
                    hits[pid] += 1
        return sorted(hits, key=lambda pid: (-hits[pid], self.order[pid]))[:limit]
