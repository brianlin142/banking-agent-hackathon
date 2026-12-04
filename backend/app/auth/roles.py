"""角色表（README 14.3.1，正本；前端 frontend/src/auth/roles.ts 照 GET /api/me 的 modules 顯示）。

介面約定（子代理只能「加」不能「改」）：
- ROLES：role → 名稱、部門
- ROLE_MODULES：role → 可用模組（wealth／credit／kb／account／admin／retail）
- MODULE_WORKFLOW：模組 → workflow_id（建 session 時檢查用）
- ROLE_VIEW：role → 進模組時的視角（advisor／supervisor）；管理員可在前端切
- ROLE_POSTERS：role → 首頁海報 key 的順序（README 14.5.1）
"""
from __future__ import annotations

ROLES: dict[str, dict] = {
    "advisor": {"name": "理專", "dept": "財富管理部"},
    "wealth_supervisor": {"name": "財管主管", "dept": "財富管理部"},
    "rm": {"name": "企金 RM", "dept": "企業金融部"},
    "credit_reviewer": {"name": "審查部", "dept": "授信審查部"},
    "admin": {"name": "系統管理員", "dept": "資訊處"},
    # 流程 C 法遵檢核（README 第 15 節）
    "compliance_officer": {"name": "法遵專員", "dept": "法令遵循處"},
    "compliance_head": {"name": "法遵主管", "dept": "法令遵循處"},
}

ALL_MODULES = ("wealth", "credit", "compliance", "kb", "account", "admin", "retail")

ROLE_MODULES: dict[str, tuple[str, ...]] = {
    "advisor": ("wealth", "kb", "account"),
    "wealth_supervisor": ("wealth", "kb", "account"),
    "rm": ("credit", "kb", "account"),
    "credit_reviewer": ("credit", "kb", "account"),
    "admin": ALL_MODULES,
    "compliance_officer": ("compliance", "kb", "account"),
    "compliance_head": ("compliance", "kb", "account"),
}

MODULE_WORKFLOW: dict[str, str] = {
    "wealth": "wealth_proposal",
    "credit": "credit_memo",
    "retail": "retail_demo",
}

# 一個模組有多個流程時（流程 C：C1 文件審查、C2 法規異動）
MODULE_WORKFLOWS_EXTRA: dict[str, tuple[str, ...]] = {
    "compliance": ("compliance_review", "reg_change"),
}

ROLE_VIEW: dict[str, str] = {
    "advisor": "advisor",
    "wealth_supervisor": "supervisor",
    "rm": "advisor",
    "credit_reviewer": "supervisor",
    "admin": "advisor",
    "compliance_officer": "advisor",     # 審查人
    "compliance_head": "supervisor",     # 核決人
}

ROLE_POSTERS: dict[str, tuple[str, str, str]] = {
    "advisor": ("my_clients", "proposals", "latest_rules"),
    "wealth_supervisor": ("review_queue", "proposals", "latest_rules"),
    "rm": ("my_cases", "flags", "latest_rules"),
    "credit_reviewer": ("credit_queue", "flags", "latest_rules"),
    "admin": ("system", "review_queue", "credit_queue"),
    "compliance_officer": ("review_queue_cp", "reg_updates", "latest_rules"),
    "compliance_head": ("opinion_pending", "reg_updates", "latest_rules"),
}

PERMS = ("admin", "member")

# 角色限定的 API（鐵律 17：權限在後端檢查）
WEALTH_REVIEW_ROLES = ("wealth_supervisor", "admin")   # /api/review/queue、POST /api/proposals/{id}/review
CREDIT_DECISION_ROLES = ("credit_reviewer", "admin")   # POST /api/credit/reports/{id}/decision
COMPLIANCE_ROLES = ("compliance_officer", "compliance_head", "admin")   # /api/compliance/*（送審除外）
COMPLIANCE_SIGN_ROLES = ("compliance_head", "admin")   # submit_opinion、create_notice 的確認（鐵律 20）


def role_name(role: str) -> str:
    return ROLES.get(role, {}).get("name", role)


def modules_for(role: str) -> list[str]:
    return list(ROLE_MODULES.get(role, ("kb", "account")))


def workflows_for(role: str) -> list[str]:
    out: list[str] = []
    for m in modules_for(role):
        if m in MODULE_WORKFLOW:
            out.append(MODULE_WORKFLOW[m])
        out.extend(MODULE_WORKFLOWS_EXTRA.get(m, ()))
    return out
