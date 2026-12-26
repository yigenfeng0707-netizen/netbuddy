"""安全与治理（模块22）：RBAC、数据范围权限、工具白名单、审计。"""
from __future__ import annotations

import datetime as dt

from .config import DEFAULT_TOOL_WHITELIST
from .db import connect

ROLE_PERMISSIONS = {
    "viewer": {"tools": ["query_metric", "calculate_ranking", "identify_red_light",
                         "analyze_trend", "get_period_summary"], "write": False},
    "analyst": {"tools": DEFAULT_TOOL_WHITELIST, "write": True},
    "admin": {"tools": DEFAULT_TOOL_WHITELIST, "write": True},
}

ROLE_DATA_SCOPE = {
    "viewer": None,   # None 表示全部地市可读
    "analyst": None,
    "admin": None,
}


def check_tool_permission(role: str, tool_name: str) -> tuple[bool, str]:
    perm = ROLE_PERMISSIONS.get(role)
    if not perm:
        return False, f"未知角色: {role}"
    if tool_name not in perm["tools"]:
        return False, f"角色 {role} 无权调用工具 {tool_name}"
    return True, "ok"


def check_write_permission(role: str, human_confirmed: bool) -> tuple[bool, str]:
    perm = ROLE_PERMISSIONS.get(role)
    if not perm:
        return False, f"未知角色: {role}"
    if not perm["write"]:
        return False, f"角色 {role} 无写操作权限"
    if not human_confirmed:
        return False, "写操作必须经人工确认（require_human_confirmation=true）"
    return True, "ok"


def audit(actor: str, role: str, action: str, target: str, detail: str = "") -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO audit_log (actor, role, action, target, detail, created_at) VALUES (?,?,?,?,?,?)",
            (actor, role, action, target, detail, dt.datetime.now().isoformat(timespec="seconds")),
        )
