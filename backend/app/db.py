"""SQLite 数据底座：竞赛-周期-指标-地市四级模型与批次/规则追溯。"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from typing import Iterable

from .config import DB_PATH

SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS competition (
    competition_id TEXT PRIMARY KEY,
    competition_name TEXT NOT NULL,
    business_line TEXT,
    description TEXT,
    owner TEXT,
    status TEXT
);
CREATE TABLE IF NOT EXISTS competition_period (
    period_id TEXT PRIMARY KEY,
    competition_id TEXT NOT NULL REFERENCES competition(competition_id),
    period_name TEXT NOT NULL,
    start_date TEXT,
    end_date TEXT,
    sequence INTEGER,
    status TEXT
);
CREATE TABLE IF NOT EXISTS city_info (
    city_id TEXT PRIMARY KEY,
    city_name TEXT NOT NULL,
    area TEXT,
    city_type TEXT,
    data_scope TEXT
);
CREATE TABLE IF NOT EXISTS metric_definition (
    metric_id TEXT PRIMARY KEY,
    metric_name TEXT NOT NULL,
    unit TEXT,
    direction TEXT NOT NULL CHECK(direction IN ('正向','逆向')),
    baseline_value REAL,
    challenge_value REAL,
    red_threshold REAL,
    ranking_rule TEXT,
    met_rule TEXT
);
CREATE TABLE IF NOT EXISTS metric_rule (
    rule_version TEXT NOT NULL,
    metric_id TEXT NOT NULL REFERENCES metric_definition(metric_id),
    direction TEXT NOT NULL,
    challenge_value REAL NOT NULL,
    red_operator TEXT NOT NULL,
    red_threshold REAL NOT NULL,
    attainment_formula TEXT NOT NULL,
    rank_order TEXT NOT NULL,
    effective_period TEXT,
    PRIMARY KEY (rule_version, metric_id)
);
CREATE TABLE IF NOT EXISTS import_batch (
    batch_id TEXT PRIMARY KEY,
    source_file TEXT,
    imported_at TEXT,
    row_count INTEGER,
    quality_report TEXT
);
CREATE TABLE IF NOT EXISTS metric_result (
    competition_id TEXT NOT NULL,
    period_id TEXT NOT NULL REFERENCES competition_period(period_id),
    metric_id TEXT NOT NULL REFERENCES metric_definition(metric_id),
    city_id TEXT NOT NULL REFERENCES city_info(city_id),
    actual_value REAL NOT NULL,
    source_file TEXT,
    import_batch TEXT REFERENCES import_batch(batch_id),
    data_status TEXT NOT NULL DEFAULT '正常',
    PRIMARY KEY (period_id, metric_id, city_id)
);
CREATE TABLE IF NOT EXISTS data_anomaly (
    anomaly_id TEXT PRIMARY KEY,
    batch_id TEXT,
    anomaly_type TEXT,
    period_id_raw TEXT,
    city_id TEXT,
    metric_id TEXT,
    actual_value_raw TEXT,
    problem_desc TEXT,
    suggested_handling TEXT
);
CREATE TABLE IF NOT EXISTS work_order (
    work_order_id TEXT PRIMARY KEY,
    period_id TEXT,
    city_id TEXT,
    metric_id TEXT,
    problem_type TEXT,
    problem_desc TEXT,
    suggestion TEXT,
    responsible_dept TEXT,
    deadline TEXT,
    status TEXT,
    source TEXT,
    human_confirmed INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS alert_record (
    alert_id TEXT PRIMARY KEY,
    period_id TEXT,
    city_id TEXT,
    metric_id TEXT,
    alert_level TEXT,
    reason TEXT,
    status TEXT,
    created_at TEXT
);
CREATE TABLE IF NOT EXISTS audit_log (
    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
    actor TEXT,
    role TEXT,
    action TEXT,
    target TEXT,
    detail TEXT,
    created_at TEXT
);
CREATE TABLE IF NOT EXISTS agent_task (
    task_id TEXT PRIMARY KEY,
    user_query TEXT,
    role TEXT,
    status TEXT,
    steps_json TEXT,
    result_json TEXT,
    created_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_result_period_metric ON metric_result(period_id, metric_id);
CREATE INDEX IF NOT EXISTS idx_result_city ON metric_result(city_id);
"""


@contextmanager
def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)


def rows_to_dicts(rows: Iterable[sqlite3.Row]) -> list[dict]:
    return [dict(r) for r in rows]
