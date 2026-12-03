"""T-HN-010 檢索命中率、T-HN-011 找不到（黃金集 data/kb_golden.jsonl）。"""
from pathlib import Path

from app.kb.golden import evaluate, load_golden
from app.kb.search import KnowledgeBase

ROOT = Path(__file__).resolve().parents[2]


def report():
    rows = load_golden(ROOT / "data" / "kb_golden.jsonl")
    assert len(rows) == 20 and sum(1 for r in rows if r["doc_id"]) == 17
    return evaluate(KnowledgeBase.from_dirs(ROOT / "data" / "kb"), rows)


def test_T_HN_010_recall_at_5(no_network):
    r = report()
    print(f"\nrecall@5 = {r['recall_at_5']:.1%}")
    misses = [d["id"] for d in r["details"] if d["doc_id"] and not d["ok"]]
    assert r["recall_at_5"] >= 0.9, f"沒命中：{misses}"


def test_T_HN_010_code_query_uses_exact_match():
    kb = KnowledgeBase.from_dirs(ROOT / "data" / "kb")
    result = kb.search("ＤＭ－ＬＮ－１０２ 是什麼？")  # 全形也要對得到
    assert result.code_hits and result.passages[0].doc_id == "KB-06"


def test_T_HN_011_unanswerable_questions_are_not_found(no_network):
    r = report()
    bad = [d["id"] for d in r["details"] if not d["doc_id"] and not d["ok"]]
    assert r["not_found_total"] == 3 and not bad, f"應該找不到卻有結果：{bad}"
