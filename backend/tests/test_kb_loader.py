"""T-HN-009 知識庫載入與切段。"""
import re
from pathlib import Path

import pytest

from app.kb.chunker import MAX_CHARS, chunk_document
from app.kb.loader import REQUIRED_FIELDS, KBFormatError, load_documents, parse_document
from app.kb.search import KnowledgeBase

KB_DIR = Path(__file__).resolve().parents[2] / "data" / "kb"
SEPARATOR = re.compile(r"^\|[\s:\-|]+\|$")


def table_groups(text: str) -> list[list[str]]:
    groups, current = [], []
    for line in text.splitlines():
        if line.lstrip().startswith("|"):
            current.append(line.strip())
        elif current:
            groups.append(current)
            current = []
    if current:
        groups.append(current)
    return groups


def test_T_HN_009_documents_parse_with_front_matter():
    docs = load_documents(KB_DIR)
    assert len(docs) == 12
    assert len({d.doc_id for d in docs}) == 12
    for d in docs:
        for f in REQUIRED_FIELDS:
            assert getattr(d, f), f"{d.path} 缺 {f}"
        assert "虛構資料" in d.body
        assert "華南" not in d.body and "華南" not in d.title


def test_T_HN_009_passages_have_ids_and_fit_limit():
    kb = KnowledgeBase.from_dirs(KB_DIR)
    assert kb.passages
    for p in kb.passages:
        assert re.fullmatch(r"KB-\d{2}-\d{2}", p.id)
        assert p.title and p.heading_path and p.text.strip()
        assert len(p.text) <= MAX_CHARS, f"{p.id} 超過上限"
        assert p.text_index.startswith(p.title)
        for group in table_groups(p.text):
            assert len(group) >= 2 and SEPARATOR.match(group[1]), f"{p.id} 的表格沒有表頭"
    assert len({p.id for p in kb.passages}) == len(kb.passages)


def test_T_HN_009_long_table_is_split_with_header_repeated():
    rows = "\n".join(f"| 項目{i:03d} | 這是一列很長的說明文字，用來測試表格超過上限時的切法 | NT${i * 10} |" for i in range(40))
    doc = parse_document(
        "---\ndoc_id: KB-98\ntitle: 長表格\ncategory: 費用\naudience: [個人]\nversion: v1\neffective_date: 2026-01-01\n---\n"
        f"## 一、費用表\n\n| 項目 | 說明 | 費用 |\n|---|---|---|\n{rows}\n")
    passages = chunk_document(doc)
    assert len(passages) > 1
    for p in passages:
        assert p.kind == "table_rowgroup" and len(p.text) <= MAX_CHARS
        assert p.text.startswith("表格：一、費用表\n| 項目 | 說明 | 費用 |\n|---|---|---|")


def test_T_HN_009_bad_front_matter_is_rejected():
    with pytest.raises(KBFormatError):
        parse_document("---\ndoc_id: KB-97\ntitle: 缺欄位\n---\n內文\n")
