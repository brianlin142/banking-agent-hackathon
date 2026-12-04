"""首頁 API（F-89，README 14.5）：GET /api/home。

使用者從 request.state.user 讀（全站驗證放進去的約定：dict 有 user_id、name、role、perm）；拿不到回 401。
資料全部由 home.build_home 用程式算，不呼叫模型、不連網（鐵律 19）。
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from .home import build_home

router = APIRouter(prefix="/api")


@router.get("/home")
def home(request: Request) -> dict:
    user = getattr(request.state, "user", None)
    if not isinstance(user, dict) or not user.get("user_id") or not user.get("role"):
        raise HTTPException(401, detail={"detail": "請重新登入。", "code": "unauthorized"})
    return build_home(user)
