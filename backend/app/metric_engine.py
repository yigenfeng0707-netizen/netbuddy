"""确定性指标计算引擎（模块9）。

关键原则：排名、达标、红灯等关键数值由程序计算，大模型不参与。
规则口径与 02_模拟数据包_学员版.xlsx 的「指标规则」保持一致，规则版本 RULE-V1.0。
"""
from __future__ import annotations

from typing import Any, Iterable

from .config import RULE_VERSION


def calculate_metric(
    actual: float | None,
    challenge: float | None,
    red_threshold: float | None,
    direction: str,
) -> dict[str, Any]:
    """计算单条指标结果的达标率、达标与红灯判定。"""
    if actual is None or challenge is None or red_threshold is None:
        raise ValueError("actual、challenge和red_threshold不能为空")
    if direction not in ("正向", "逆向"):
        raise ValueError("direction仅支持正向或逆向")

    if direction == "正向":
        attainment = (actual / challenge * 100) if challenge else 0.0
        is_met = actual >= challenge
        is_red = actual < red_threshold
        formula = "实际值/挑战值×100%"
    else:
        # 逆向指标零值特殊处理：actual 为 0 时达标率按 100% 处理，避免除零
        if actual == 0:
            attainment = 100.0
        else:
            attainment = challenge / actual * 100
        is_met = actual <= challenge
        is_red = actual > red_threshold
        formula = "挑战值/实际值×100%"

    return {
        "attainment_rate_pct": round(attainment, 2),
        "is_met": bool(is_met),
        "is_red": bool(is_red),
        "direction": direction,
        "attainment_formula": formula,
        "rule_version": RULE_VERSION,
    }


def rank_values(rows: Iterable[dict], direction: str) -> list[dict]:
    """按指标方向对同一（周期，指标）内地市排名：正向降序、逆向升序。"""
    if direction not in ("正向", "逆向"):
        raise ValueError("direction仅支持正向或逆向")
    ordered = sorted(rows, key=lambda x: x["actual_value"], reverse=(direction == "正向"))
    return [{**row, "rank": idx + 1} for idx, row in enumerate(ordered)]


def compute_period_metric(
    rows: list[dict],
    direction: str,
    challenge: float,
    red_threshold: float,
) -> list[dict]:
    """对一组同周期同指标的地市结果，一次性计算达标率、达标、红灯与排名。"""
    enriched = []
    for row in rows:
        calc = calculate_metric(row["actual_value"], challenge, red_threshold, direction)
        enriched.append({**row, **calc})
    return rank_values(enriched, direction)


def period_over_period(actual: float, previous: float | None) -> dict[str, Any]:
    """环比变化（绝对值与百分比）。"""
    if previous is None or previous == 0:
        return {"delta": None, "delta_pct": None, "available": False}
    delta = round(actual - previous, 4)
    return {
        "delta": delta,
        "delta_pct": round(delta / abs(previous) * 100, 2),
        "available": True,
    }
