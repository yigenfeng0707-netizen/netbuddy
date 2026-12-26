"""Agent 可调用业务工具集（模块12）。

每个 Tool 遵循统一契约：参数 Schema、结构化返回、错误码、权限要求、结果可追溯。
所有结果均来自数据库与确定性规则引擎，禁止在工具内伪造数据。
"""
from __future__ import annotations

from typing import Any

from .config import CURRENT_PERIOD, RULE_VERSION
from .db import connect, rows_to_dicts
from .metric_engine import compute_period_metric, period_over_period


def _err(code: str, message: str) -> dict[str, Any]:
    return {"success": False, "error_code": code, "message": message}


def _meta(tool: str) -> dict[str, str]:
    return {"tool": tool, "rule_version": RULE_VERSION, "source": "metric_result + metric_rule"}


def _get_rules() -> dict[str, dict]:
    with connect() as conn:
        return {r["metric_id"]: dict(r) for r in conn.execute("SELECT * FROM metric_rule WHERE rule_version=?", (RULE_VERSION,))}


def _get_metric_names() -> dict[str, str]:
    with connect() as conn:
        return {r["metric_id"]: r["metric_name"] for r in conn.execute("SELECT metric_id, metric_name FROM metric_definition")}


def _get_city_names() -> dict[str, str]:
    with connect() as conn:
        return {r["city_id"]: r["city_name"] for r in conn.execute("SELECT city_id, city_name FROM city_info")}


def _period_rows(period_id: str, metric_id: str) -> list[dict]:
    with connect() as conn:
        return rows_to_dicts(conn.execute(
            "SELECT * FROM metric_result WHERE period_id=? AND metric_id=?",
            (period_id, metric_id),
        ).fetchall())


def query_metric(period_id: str = CURRENT_PERIOD, metric_id: str = "M001", city_id: str | None = None) -> dict[str, Any]:
    """查询指定周期、指标（可限定地市）的实测值与达标情况。"""
    rules = _get_rules()
    if metric_id not in rules:
        return _err("INVALID_PARAMETER", f"metric_id不存在或未授权: {metric_id}")
    rule = rules[metric_id]
    rows = _period_rows(period_id, metric_id)
    if not rows:
        return _err("NO_DATA", f"周期{period_id}指标{metric_id}无数据")
    computed = compute_period_metric(rows, rule["direction"], rule["challenge_value"], rule["red_threshold"])
    names = _get_metric_names()
    cities = _get_city_names()
    items = []
    for r in computed:
        if city_id and r["city_id"] != city_id:
            continue
        items.append({
            "city_id": r["city_id"], "city_name": cities.get(r["city_id"], r["city_id"]),
            "metric_id": metric_id, "metric_name": names.get(metric_id, metric_id),
            "period_id": period_id, "actual_value": r["actual_value"],
            "attainment_rate_pct": r["attainment_rate_pct"],
            "is_met": r["is_met"], "is_red": r["is_red"], "rank": r["rank"],
            "direction": rule["direction"], "challenge_value": rule["challenge_value"],
            "red_threshold": rule["red_threshold"],
        })
    if city_id and not items:
        return _err("INVALID_PARAMETER", f"city_id不存在或无数据: {city_id}")
    return {"success": True, "data": {"items": items, "count": len(items)}, "meta": _meta("query_metric")}


def calculate_ranking(period_id: str = CURRENT_PERIOD, metric_id: str = "M001") -> dict[str, Any]:
    """按指标方向计算单指标地市排名（正向降序、逆向升序）。"""
    res = query_metric(period_id, metric_id)
    if not res["success"]:
        return res
    items = sorted(res["data"]["items"], key=lambda x: x["rank"])
    return {
        "success": True,
        "data": {"period_id": period_id, "metric_id": metric_id, "ranking": items},
        "meta": _meta("calculate_ranking"),
    }


def identify_red_light(period_id: str = CURRENT_PERIOD, metric_id: str | None = None) -> dict[str, Any]:
    """识别周期内的红灯记录；metric_id 为空时扫描全部指标。"""
    rules = _get_rules()
    names = _get_metric_names()
    cities = _get_city_names()
    target_metrics = [metric_id] if metric_id else list(rules.keys())
    if metric_id and metric_id not in rules:
        return _err("INVALID_PARAMETER", f"metric_id不存在: {metric_id}")
    reds = []
    for mid in target_metrics:
        rule = rules[mid]
        comp = compute_period_metric(_period_rows(period_id, mid), rule["direction"], rule["challenge_value"], rule["red_threshold"])
        for r in comp:
            if r["is_red"]:
                reds.append({
                    "period_id": period_id, "city_id": r["city_id"],
                    "city_name": cities.get(r["city_id"], r["city_id"]),
                    "metric_id": mid, "metric_name": names.get(mid, mid),
                    "actual_value": r["actual_value"], "red_threshold": rule["red_threshold"],
                    "direction": rule["direction"], "rank": r["rank"],
                })
    return {"success": True, "data": {"period_id": period_id, "red_count": len(reds), "items": reds}, "meta": _meta("identify_red_light")}


def analyze_trend(period_id: str = CURRENT_PERIOD, metric_id: str = "M001", city_id: str | None = None) -> dict[str, Any]:
    """分析某指标环比变化（当前周期 vs 上一周期）。"""
    rules = _get_rules()
    if metric_id not in rules:
        return _err("INVALID_PARAMETER", f"metric_id不存在: {metric_id}")
    with connect() as conn:
        periods = rows_to_dicts(conn.execute(
            "SELECT period_id FROM competition_period ORDER BY sequence DESC"
        ).fetchall())
    seq = [p["period_id"] for p in periods]
    if period_id not in seq:
        return _err("INVALID_PARAMETER", f"period_id不存在: {period_id}")
    idx = seq.index(period_id)
    previous = seq[idx + 1] if idx + 1 < len(seq) else None
    cur = _period_rows(period_id, metric_id)
    prev = {r["city_id"]: r["actual_value"] for r in _period_rows(previous, metric_id)} if previous else {}
    cities = _get_city_names()
    items = []
    for r in cur:
        if city_id and r["city_id"] != city_id:
            continue
        items.append({
            "city_id": r["city_id"], "city_name": cities.get(r["city_id"], r["city_id"]),
            "current_period": period_id, "current_value": r["actual_value"],
            "previous_period": previous, "previous_value": prev.get(r["city_id"]),
            **period_over_period(r["actual_value"], prev.get(r["city_id"])),
        })
    return {
        "success": True,
        "data": {"metric_id": metric_id, "current_period": period_id,
                 "previous_period": previous, "items": items},
        "meta": _meta("analyze_trend"),
    }


def get_period_summary(period_id: str = CURRENT_PERIOD) -> dict[str, Any]:
    """汇总周期内各指标达标地市数、红灯地市数与达标率。"""
    rules = _get_rules()
    names = _get_metric_names()
    items = []
    for mid, rule in rules.items():
        comp = compute_period_metric(_period_rows(period_id, mid), rule["direction"], rule["challenge_value"], rule["red_threshold"])
        met = sum(1 for r in comp if r["is_met"])
        red = sum(1 for r in comp if r["is_red"])
        items.append({
            "metric_id": mid, "metric_name": names.get(mid, mid),
            "city_count": len(comp), "met_city_count": met, "red_city_count": red,
            "met_rate_pct": round(met / len(comp) * 100, 2) if comp else 0.0,
        })
    return {"success": True, "data": {"period_id": period_id, "items": items}, "meta": _meta("get_period_summary")}


TOOL_REGISTRY = {
    "query_metric": query_metric,
    "calculate_ranking": calculate_ranking,
    "identify_red_light": identify_red_light,
    "analyze_trend": analyze_trend,
    "get_period_summary": get_period_summary,
}
