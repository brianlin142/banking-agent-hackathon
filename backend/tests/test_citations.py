"""T-HN-013 引用合法：不在這一輪搜尋結果裡的引用 ID 會被標成無效（固定字串，不需要模型）。"""
from app.kb.citations import find_citations, validate_citations


def test_T_HN_013_invalid_citations_are_flagged():
    known = {"KB-01-02": {"id": "KB-01-02", "text": "跨行轉帳 NT$15"}}
    text = "跨行轉帳每筆 NT$15 [KB-01-02]，每日上限 NT$300 萬 [KB-02-02]。"
    result = validate_citations(text, known)
    assert [(c["id"], c["valid"]) for c in result] == [("KB-01-02", True), ("KB-02-02", False)]
    assert result[0]["passage"]["text"] == "跨行轉帳 NT$15" and result[1]["passage"] is None


def test_T_HN_013_find_citations_formats():
    text = "A [KB-01-02, KB-02-01] B [KB-01-02] C KB-03-01（沒有括號不算） D [1]"
    assert find_citations(text) == ["KB-01-02", "KB-02-01"]
    assert find_citations("") == []
