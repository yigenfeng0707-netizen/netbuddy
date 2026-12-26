"""自然语言问数意图解析（模块11）。

输出符合 JSON Schema 的结构化查询条件；缺少必要参数时返回待确认字段，不擅自猜测。
教学版采用确定性词典+规则解析，保证结果可复核；预留可选 LLM 增强接口。
"""
from __future__ import annotations

import re
from typing import Any

from .config import CURRENT_PERIOD

INTENT_SCHEMA = {
    "type": "object",
    "required": ["intent", "confidence", "parameters", "missing_fields"],
    "properties": {
        "intent": {"enum": ["metric_query", "ranking_query", "red_light_query",
                            "trend_query", "compare_query", "summary_query", "unknown"]},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "parameters": {"type": "object"},
        "missing_fields": {"type": "array", "items": {"type": "string"}},
    },
}

METRIC_KEYWORDS = {
    "M001": ["网络覆盖率", "覆盖率"],
    "M002": ["5G驻留比", "驻留比"],
    "M003": ["用户感知速率", "感知速率"],
    "M004": ["网络掉线率", "掉线率"],
    "M005": ["网络拥塞率", "拥塞率"],
    "M006": ["故障平均修复时长", "修复时长", "故障修复"],
    "M007": ["投诉率", "投诉"],
    "M008": ["业务可用率", "可用率"],
}

INTENT_KEYWORDS = {
    "ranking_query": ["排名", "排行", "第几", "名次", "排序"],
    "red_light_query": ["红灯", "预警", "异常", "不达标", "未达标"],
    "trend_query": ["趋势", "环比", "变化", "走势", "同比"],
    "compare_query": ["对比", "比较", " versus ", "和"],
    "summary_query": ["汇总", "总览", "整体", "总体", "概况", "总结"],
    "metric_query": ["查询", "多少", "指标", "数值", "实际值", "达标率"],
}


def _load_dicts() -> tuple[dict[str, str], dict[str, str]]:
    from .db import connect, rows_to_dicts
    with connect() as conn:
        metrics = {r["metric_name"]: r["metric_id"] for r in conn.execute("SELECT metric_id, metric_name FROM metric_definition")}
        cities = {r["city_name"]: r["city_id"] for r in conn.execute("SELECT city_id, city_name FROM city_info")}
    return metrics, cities


def parse_intent(question: str) -> dict[str, Any]:
    """将自然语言转换为结构化查询意图。"""
    q = (question or "").strip()
    if not q:
        return {"intent": "unknown", "confidence": 0.0, "parameters": {}, "missing_fields": ["question"]}

    # 周期：P2026-12 或 2026年12月
    period = CURRENT_PERIOD
    m = re.search(r"P(20\d{2})-(\d{2})", q)
    if m:
        period = m.group(0)
    else:
        m2 = re.search(r"(20\d{2})年(\d{1,2})月", q)
        if m2:
            period = f"P{m2.group(1)}-{int(m2.group(2)):02d}"

    # 指标
    metric_id = None
    for mid, kws in METRIC_KEYWORDS.items():
        if any(kw in q for kw in kws):
            metric_id = mid
            break

    # 地市
    _, cities = _load_dicts()
    city_id = None
    for cname, cid in cities.items():
        if cname in q or cname.replace("市", "") in q:
            city_id = cid
            break

    # 意图打分
    scores = {k: sum(1 for kw in kws if kw in q) for k, kws in INTENT_KEYWORDS.items()}
    best = max(scores, key=scores.get)
    intent = best if scores[best] > 0 else "unknown"
    confidence = round(min(0.95, 0.55 + 0.15 * scores.get(intent, 0)), 2)

    # 部分意图无需具体指标（红灯全量 / 汇总）
    need_metric = intent not in ("red_light_query", "summary_query")
    missing = []
    if need_metric and not metric_id:
        missing.append("metric_id")

    params = {"period_id": period, "metric_id": metric_id, "city_id": city_id,
              "dimension": "city" if intent == "ranking_query" else None}
    return {
        "intent": intent,
        "confidence": confidence,
        "parameters": params,
        "missing_fields": missing,
        "schema": INTENT_SCHEMA,
    }
