"""多源数据接入与清洗（模块7）。

支持 04_原始数据文件 中字段名不统一的多份 Excel：
- 字段集A：统计周期/地市名称/考评指标编码/实测值
- 字段集B：周期/城市/指标ID/结果值
通过字段映射配置统一为标准字段，识别异常并分层保存，不把异常混入正式结果。
"""
from __future__ import annotations

import datetime as dt
import sqlite3
import uuid
from pathlib import Path
from typing import Any

import pandas as pd

from .config import COMPETITION_ID, RAW_DIR, STANDARD_DIR
from .db import connect, rows_to_dicts

# 字段集A/B → 标准字段映射
FIELD_MAP = {
    "统计周期": "period_id", "周期": "period_id", "period_id": "period_id",
    "地市名称": "city_name", "城市": "city_name", "city_name": "city_name",
    "考评指标编码": "metric_id", "指标ID": "metric_id", "metric_id": "metric_id",
    "实测值": "actual_value", "结果值": "actual_value", "actual_value": "actual_value",
}

CITY_NAME_TO_ID = {f"{c}市": f"C{i:03d}" for i, c in enumerate("ABCDEFGH", start=1)}


def _normalize_period(raw: Any) -> str | None:
    """将 '2026/12月'、'2026-12' 等周期值归一为 P2026-12。"""
    if raw is None:
        return None
    s = str(raw).strip()
    if s.startswith("P") and len(s) == 7:
        return s
    digits = "".join(ch for ch in s if ch.isdigit())
    if len(digits) == 6:
        return f"P{digits[:4]}-{digits[4:]}"
    return None


def _clean_numeric(raw: Any) -> float | None:
    """清洗数值：去除文本噪声（如 '约280Mbps'），无法解析返回 None。"""
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    s = str(raw).strip()
    try:
        return float(s)
    except ValueError:
        return None


def load_reference_tables() -> dict[str, pd.DataFrame]:
    """读取标准化数据包中的竞赛、周期、地市、指标字典与规则。"""
    std_file = STANDARD_DIR / "02_模拟数据包_学员版.xlsx"
    xl = pd.ExcelFile(std_file)
    return {sheet: xl.parse(sheet) for sheet in xl.sheet_names}


def seed_metadata() -> dict[str, int]:
    """将竞赛、周期、地市、指标字典、指标规则、工单样例写入数据库。"""
    tables = load_reference_tables()
    counts: dict[str, int] = {}
    with connect() as conn:
        for _, r in tables["竞赛信息"].iterrows():
            conn.execute(
                "INSERT OR REPLACE INTO competition VALUES (?,?,?,?,?,?)",
                (r["competition_id"], r["competition_name"], r["business_line"],
                 r["description"], r["owner"], r["status"]),
            )
        counts["competition"] = len(tables["竞赛信息"])

        for _, r in tables["周期信息"].iterrows():
            conn.execute(
                "INSERT OR REPLACE INTO competition_period VALUES (?,?,?,?,?,?,?)",
                (r["period_id"], COMPETITION_ID, r["period_name"], r["start_date"],
                 r["end_date"], r["sequence"], r["status"]),
            )
        counts["period"] = len(tables["周期信息"])

        for _, r in tables["地市信息"].iterrows():
            conn.execute(
                "INSERT OR REPLACE INTO city_info VALUES (?,?,?,?,?)",
                (r["city_id"], r["city_name"], r["area"], r["city_type"], r["data_scope"]),
            )
        counts["city"] = len(tables["地市信息"])

        for _, r in tables["指标字典"].iterrows():
            conn.execute(
                "INSERT OR REPLACE INTO metric_definition VALUES (?,?,?,?,?,?,?,?,?)",
                (r["metric_id"], r["metric_name"], r["unit"], r["direction"],
                 r["baseline_value"], r["challenge_value"], r["red_threshold"],
                 r["ranking_rule"], r["met_rule"]),
            )
        counts["metric"] = len(tables["指标字典"])

        for _, r in tables["指标规则"].iterrows():
            conn.execute(
                "INSERT OR REPLACE INTO metric_rule VALUES (?,?,?,?,?,?,?,?,?)",
                (r["rule_version"], r["metric_id"], r["direction"], r["challenge_value"],
                 r["red_operator"], r["red_threshold"], r["attainment_formula"],
                 r["rank_order"], r["effective_period"]),
            )
        counts["rule"] = len(tables["指标规则"])

        for _, r in tables["工单样例"].iterrows():
            conn.execute(
                """INSERT OR REPLACE INTO work_order
                   (work_order_id, period_id, city_id, metric_id, problem_type,
                    problem_desc, suggestion, responsible_dept, deadline, status, source, human_confirmed)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (r["work_order_id"], r["period_id"], r["city_id"], r["metric_id"],
                 r["problem_type"], r["problem_desc"], r["suggestion"],
                 r["responsible_dept"], r["deadline"], r["status"], r["source"], 1),
            )
        counts["work_order"] = len(tables["工单样例"])
    return counts


def ingest_standard_results() -> dict[str, Any]:
    """导入标准化数据包中的 256 条指标结果（含导入批次记录）。"""
    tables = load_reference_tables()
    batch_id = f"IMP-STD-{dt.datetime.now().strftime('%Y%m%d%H%M%S')}"
    df = tables["指标结果"]
    with connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO import_batch VALUES (?,?,?,?,?)",
            (batch_id, "02_模拟数据包_学员版.xlsx", dt.datetime.now().isoformat(timespec="seconds"),
             len(df), "标准数据包，全部正常"),
        )
        for _, r in df.iterrows():
            conn.execute(
                """INSERT OR REPLACE INTO metric_result
                   (competition_id, period_id, metric_id, city_id, actual_value, source_file, import_batch, data_status)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (r["competition_id"], r["period_id"], r["metric_id"], r["city_id"],
                 float(r["actual_value"]), r["source_file"], batch_id, r["data_status"]),
            )
    return {"batch_id": batch_id, "rows": len(df)}


def ingest_raw_excel(path: Path) -> dict[str, Any]:
    """导入单份原始数据文件：字段映射、清洗、异常识别与质量报告。

    异常记录写入 data_anomaly，不混入 metric_result。
    """
    xl = pd.ExcelFile(path)
    batch_id = f"IMP-RAW-{uuid.uuid4().hex[:8].upper()}"
    total, good, bad = 0, 0, 0
    anomalies: list[dict] = []
    with connect() as conn:
        for sheet in xl.sheet_names:
            df = xl.parse(sheet)
            for idx, row in df.iterrows():
                total += 1
                mapped: dict[str, Any] = {}
                for col, val in row.items():
                    key = FIELD_MAP.get(str(col).strip())
                    if key:
                        mapped[key] = val
                period = _normalize_period(mapped.get("period_id"))
                city_name = str(mapped.get("city_name", "")).strip()
                city_id = CITY_NAME_TO_ID.get(city_name)
                metric_id = str(mapped.get("metric_id", "")).strip()
                actual = _clean_numeric(mapped.get("actual_value"))

                reasons = []
                if not period:
                    reasons.append("周期格式异常")
                if not city_id:
                    reasons.append("地市编码缺失/非法")
                if not metric_id:
                    reasons.append("指标编码缺失")
                if actual is None:
                    reasons.append("数值缺失或类型异常")
                elif actual < 0 or actual > 1000:
                    reasons.append("超范围值")

                if reasons:
                    bad += 1
                    anomalies.append({
                        "anomaly_id": f"AN-{batch_id}-{total:03d}",
                        "batch_id": batch_id,
                        "anomaly_type": reasons[0],
                        "period_id_raw": str(mapped.get("period_id")),
                        "city_id": city_id or str(city_name),
                        "metric_id": metric_id,
                        "actual_value_raw": str(mapped.get("actual_value")),
                        "problem_desc": "；".join(reasons),
                        "suggested_handling": "隔离至异常表，人工复核，不进入正式结果",
                    })
                else:
                    try:
                        conn.execute(
                            """INSERT OR REPLACE INTO metric_result
                               (competition_id, period_id, metric_id, city_id, actual_value,
                                source_file, import_batch, data_status)
                               VALUES (?,?,?,?,?,?,?,?)""",
                            (COMPETITION_ID, period, metric_id, city_id, actual,
                             path.name, batch_id, "正常"),
                        )
                        good += 1
                    except sqlite3.IntegrityError as exc:
                        bad += 1
                        anomalies.append({
                            "anomaly_id": f"AN-{batch_id}-{total:03d}",
                            "batch_id": batch_id,
                            "anomaly_type": "引用完整性/重复",
                            "period_id_raw": str(period),
                            "city_id": city_id,
                            "metric_id": metric_id,
                            "actual_value_raw": str(actual),
                            "problem_desc": str(exc),
                            "suggested_handling": "核对字典与主键约束",
                        })
        for a in anomalies:
            conn.execute(
                """INSERT OR REPLACE INTO data_anomaly
                   (anomaly_id, batch_id, anomaly_type, period_id_raw, city_id, metric_id,
                    actual_value_raw, problem_desc, suggested_handling)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (a["anomaly_id"], a["batch_id"], a["anomaly_type"], a["period_id_raw"],
                 a["city_id"], a["metric_id"], a["actual_value_raw"], a["problem_desc"],
                 a["suggested_handling"]),
            )
        report = {"total": total, "good": good, "bad": bad, "anomalies": anomalies}
        conn.execute(
            "INSERT OR REPLACE INTO import_batch VALUES (?,?,?,?,?)",
            (batch_id, path.name, dt.datetime.now().isoformat(timespec="seconds"),
             good, f"总{total}行，合格{good}，异常{bad}"),
        )
    return report


def ingest_all_raw() -> list[dict[str, Any]]:
    """按顺序导入两份字段命名不同的原始数据文件，输出各文件质量报告。"""
    reports = []
    for name in [
        "03_本期地市指标数据_字段集A.xlsx",
        "04_历史指标数据_字段集B.xlsx",
    ]:
        path = RAW_DIR / name
        if path.exists():
            reports.append({"file": name, **ingest_raw_excel(path)})
    return reports


def load_results(period_id: str | None = None, metric_id: str | None = None) -> list[dict]:
    sql = "SELECT * FROM metric_result WHERE 1=1"
    params: list[Any] = []
    if period_id:
        sql += " AND period_id = ?"
        params.append(period_id)
    if metric_id:
        sql += " AND metric_id = ?"
        params.append(metric_id)
    with connect() as conn:
        return rows_to_dicts(conn.execute(sql, params).fetchall())
