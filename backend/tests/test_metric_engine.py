"""单元与规则一致性测试：对照讲师参考计算结果逐条校验 256 条记录。"""
from __future__ import annotations

import pandas as pd

from app.config import STANDARD_DIR
from app.db import connect, rows_to_dicts
from app.metric_engine import calculate_metric, compute_period_metric, period_over_period, rank_values


def test_positive_metric():
    r = calculate_metric(99.0, 98.5, 96.5, "正向")
    assert r["is_met"] is True and r["is_red"] is False
    assert r["attainment_rate_pct"] == 100.51


def test_inverse_metric():
    r = calculate_metric(0.30, 0.35, 0.60, "逆向")
    assert r["is_met"] is True and r["is_red"] is False


def test_positive_red():
    assert calculate_metric(95.0, 98.5, 96.5, "正向")["is_red"] is True


def test_inverse_red():
    assert calculate_metric(0.70, 0.35, 0.60, "逆向")["is_red"] is True


def test_inverse_zero_actual():
    assert calculate_metric(0, 0.35, 0.60, "逆向")["attainment_rate_pct"] == 100.0


def test_rank_positive():
    rows = [{"city_id": "C1", "actual_value": 98.0}, {"city_id": "C2", "actual_value": 99.0}]
    assert rank_values(rows, "正向")[0]["city_id"] == "C2"


def test_rank_inverse():
    rows = [{"city_id": "C1", "actual_value": 0.5}, {"city_id": "C2", "actual_value": 0.3}]
    assert rank_values(rows, "逆向")[0]["city_id"] == "C2"


def test_period_over_period():
    assert period_over_period(110, 100)["delta_pct"] == 10.0
    assert period_over_period(100, None)["available"] is False


def test_all_256_rows_match_instructor_reference():
    """核心验收：程序计算结果与讲师参考结果 256 条逐条一致。"""
    ref = pd.read_excel(STANDARD_DIR / "03_讲师参考计算与验收_仅验收基准.xlsx", sheet_name="参考计算结果")
    with connect() as conn:
        rules = {r["metric_id"]: dict(r) for r in conn.execute("SELECT * FROM metric_rule")}
        results = rows_to_dicts(conn.execute("SELECT * FROM metric_result").fetchall())
    by_key = {}
    for row in results:
        key = (row["period_id"], row["metric_id"])
        by_key.setdefault(key, []).append(row)
    computed = {}
    for (pid, mid), rows in by_key.items():
        rule = rules[mid]
        for r in compute_period_metric(rows, rule["direction"], rule["challenge_value"], rule["red_threshold"]):
            computed[(pid, mid, r["city_id"])] = r

    assert len(ref) == 256
    assert len(computed) == 256
    for _, exp in ref.iterrows():
        key = (exp["period_id"], exp["metric_id"], exp["city_id"])
        got = computed[key]
        assert abs(got["attainment_rate_pct"] - float(exp["attainment_rate_pct"])) < 0.011, key
        def yn(v):
            return v if isinstance(v, (bool,)) else str(v).strip() in ("是", "True", "1", "1.0")
        assert got["is_met"] == yn(exp["is_met"]), key
        assert got["is_red"] == yn(exp["is_red"]), key
        assert got["rank"] == int(exp["rank"]), key
