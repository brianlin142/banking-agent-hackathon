"""FastAPI 入口：/api/* 路由，加上前端 build 出來的靜態檔（同一個 port 3300）。"""
from __future__ import annotations

import json
from typing import Iterator

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .agent import loop
from .agent.session import SessionManager
from .api_cloud import clear_uploads, router as cloud_router
from .bank.store import BankError, BankStore
from .config import load_settings
from .kb.loader import KBFormatError
from .kb.search import get_kb
from .llm.gateway import get_gateway
from .llm.types import LLMError
from .tools.registry import load_tools

settings = load_settings()
store = BankStore(settings.data_dir)
sessions = SessionManager()
try:
    get_kb()  # 啟動時就載入 data/kb 並建索引（F-11），第一題不用等
except (KBFormatError, OSError) as exc:  # 文件格式錯不讓整個服務起不來（demo 穩定優先）；搜尋時會回錯誤
    print(f"[kb] 知識庫載入失敗：{exc}", flush=True)

app = FastAPI(title="banking-agent-hackathon", version="0.1.0")
app.include_router(cloud_router)  # 上傳與 AWS 狀態 API（F-30～F-35）


class SessionIn(BaseModel):
    customer_id: str


class ChatIn(BaseModel):
    session_id: str
    message: str


class DecisionIn(BaseModel):
    session_id: str
    approve: bool


def _stream(session, make_events) -> StreamingResponse:
    """把事件逐行（NDJSON）串流給前端。同一個 session 同時只處理一個請求。"""
    def body() -> Iterator[str]:
        if not session.lock.acquire(blocking=False):
            yield json.dumps({"type": "error", "message": "上一個請求還在處理中"}, ensure_ascii=False) + "\n"
            yield json.dumps({"type": "done", "status": "error"}) + "\n"
            return
        try:
            for event in make_events():
                yield json.dumps(event, ensure_ascii=False) + "\n"
        finally:
            session.lock.release()
    return StreamingResponse(body(), media_type="application/x-ndjson")


def _session(session_id: str):
    session = sessions.get(session_id)
    if session is None:
        raise HTTPException(404, "session 不存在（可能已重置），請重新整理頁面")
    return session


@app.get("/api/health")
def health() -> dict:
    try:
        gw = get_gateway()
        provider, model, error = gw.provider_name, gw.model, None
    except LLMError as exc:
        provider, model, error = settings.llm_provider, "", str(exc)
    return {"status": "ok", "llm_provider": provider, "model": model, "llm_error": error,
            "as_of": store.as_of.isoformat(), "tools": list(load_tools())}


@app.get("/api/customers")
def customers() -> list[dict]:
    return [{"customer_id": c["customer_id"], "type": c["type"], "name": c["name"],
             "subtitle": c.get("industry") or c.get("occupation", "")} for c in store.list_customers()]


@app.get("/api/customers/{customer_id}")
def customer_detail(customer_id: str) -> dict:
    try:
        c = store.get_customer(customer_id)
    except BankError as exc:
        raise HTTPException(404, str(exc))
    return {"customer": c, "accounts": store.accounts_for(customer_id), "loans": store.loans_for(customer_id)}


@app.post("/api/sessions")
def create_session(body: SessionIn) -> dict:
    try:
        store.get_customer(body.customer_id)
    except BankError as exc:
        raise HTTPException(404, str(exc))
    return {"session_id": sessions.create(body.customer_id).session_id}


@app.post("/api/chat")
def chat(body: ChatIn) -> StreamingResponse:
    if not body.message.strip():
        raise HTTPException(400, "訊息是空的")
    session = _session(body.session_id)
    return _stream(session, lambda: loop.run_turn(store, session, body.message.strip()))


@app.post("/api/actions/{action_id}")
def decide(action_id: str, body: DecisionIn) -> StreamingResponse:
    session = _session(body.session_id)
    return _stream(session, lambda: loop.resume(store, session, action_id, body.approve))


@app.post("/api/reset")
def reset() -> dict:
    """F-08：假資料回到種子狀態、清空所有對話。"""
    store.reload()
    sessions.clear()
    clear_uploads()  # 上傳暫存檔一起刪（T-HN-037）
    return {"status": "reset", "as_of": store.as_of.isoformat()}


if settings.static_dir.is_dir():
    app.mount("/", StaticFiles(directory=settings.static_dir, html=True), name="frontend")
else:
    @app.get("/", response_class=HTMLResponse)
    def no_frontend() -> str:
        return ("<h1>banking-agent-hackathon API 正在執行</h1>"
                "<p>前端還沒 build：開發時請在 frontend/ 跑 <code>npm run dev</code>，或用 docker compose 啟動。</p>")
