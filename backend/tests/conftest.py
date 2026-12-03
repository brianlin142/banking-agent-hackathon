"""測試共用設定：一律用 mock provider，每個測試都拿到乾淨的資料與 session。"""
from __future__ import annotations

import os
import tempfile
import socket

import pytest

os.environ["LLM_PROVIDER"] = "mock"
os.environ["AUDIT_LOG"] = os.path.join(tempfile.gettempdir(), "banking-agent-test-audit.jsonl")  # 測試不寫進 repo

from fastapi.testclient import TestClient  # noqa: E402

from app.llm.gateway import reset_gateway  # noqa: E402
from app.main import app, sessions, store  # noqa: E402


@pytest.fixture()
def client():
    reset_gateway()
    store.reload()
    sessions.clear()
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def no_network(monkeypatch):
    """斷網：任何對外連線都會失敗（TestClient 走記憶體，不受影響）。"""
    def blocked(*args, **kwargs):
        raise OSError("測試中禁止網路連線")
    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)


def events_of(response) -> list[dict]:
    import json
    assert response.status_code == 200, response.text
    return [json.loads(line) for line in response.text.splitlines() if line.strip()]


def new_session(client, customer_id: str = "P001", workflow_id: str | None = None) -> str:
    body = {"customer_id": customer_id, **({"workflow_id": workflow_id} if workflow_id else {})}
    return client.post("/api/sessions", json=body).json()["session_id"]


def wealth_session(client, customer_id: str = "W001") -> str:
    """流程 B（理專工作台）的 session；知識庫問答在這個流程。"""
    return new_session(client, customer_id, "wealth_proposal")
