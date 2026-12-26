"""NetBuddy 全局配置：路径、规则版本与安全边界。"""
from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
STANDARD_DIR = DATA_DIR / "standard"
DB_PATH = Path(os.getenv("NETBUDDY_DB_PATH", str(DATA_DIR / "netbuddy.db")))
REPORT_DIR = Path(os.getenv("NETBUDDY_REPORT_DIR", str(BASE_DIR / "reports")))

RULE_VERSION = "RULE-V1.0"
CURRENT_PERIOD = "P2026-12"
COMPETITION_ID = "COMP-NET-2026"

# 模型服务配置仅从环境变量读取，禁止写死密钥
MODEL_API_BASE = os.getenv("NETBUDDY_MODEL_API_BASE", "")
MODEL_API_KEY = os.getenv("NETBUDDY_MODEL_API_KEY", "")
MODEL_NAME = os.getenv("NETBUDDY_MODEL_NAME", "")

# Agent 执行控制
MAX_AGENT_STEPS = 8
TOOL_TIMEOUT_SECONDS = 10
MAX_TOOL_RETRIES = 2

# 允许的工具白名单（按角色在 security.py 中进一步收敛）
DEFAULT_TOOL_WHITELIST = [
    "query_metric",
    "calculate_ranking",
    "identify_red_light",
    "analyze_trend",
    "get_period_summary",
    "diagnose_city",
    "draft_work_order",
]
