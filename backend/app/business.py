"""业务应用（模块14/16/17/18）：短板诊断、周期预警、自动报告、工单闭环。

严格区分「事实 / 分析 / 建议」；所有数字来自后端确定性计算结果；
工单仅为待审核草稿，正式提交必须人工确认。
"""
from __future__ import annotations

import datetime as dt
import uuid
from typing import Any

from .config import CURRENT_PERIOD
from .db import connect, rows_to_dicts
from .security import audit, check_write_permission
from .tools import TOOL_REGISTRY, analyze_trend, get_period_summary, identify_red_light, query_metric


def diagnose_city(period_id: str = CURRENT_PERIOD, city_id: str | None = None) -> dict[str, Any]:
    """五层诊断：现状、排名、指标、短板、趋势；输出有证据的结论，不编造原因。"""
    summary = get_period_summary(period_id)["data"]["items"]
    reds = identify_red_light(period_id)["data"]["items"]
    if city_id:
        reds = [r for r in reds if r["city_id"] == city_id]
    diagnoses = []
    for r in reds:
        trend = analyze_trend(period_id, r["metric_id"], r["city_id"])["data"]["items"]
        t = trend[0] if trend else {}
        diagnoses.append({
            "city_id": r["city_id"], "city_name": r["city_name"],
            "metric_id": r["metric_id"], "metric_name": r["metric_name"],
            "fact": {
                "actual_value": r["actual_value"], "red_threshold": r["red_threshold"],
                "direction": r["direction"], "rank": r["rank"],
                "previous_value": t.get("previous_value"), "delta_pct": t.get("delta_pct"),
            },
            "analysis": "该指标触发红灯阈值，属于达标短板；排名与环比见事实字段。",
            "suggestion": "建议核查网络参数与资源负荷，形成待审核整改工单，由责任部门确认原因。",
            "evidence_source": "metric_result + metric_rule (RULE-V1.0)",
        })
    return {"success": True, "data": {"period_id": period_id, "city_id": city_id,
                                      "summary": summary, "diagnoses": diagnoses}}


def scan_alerts(period_id: str = CURRENT_PERIOD) -> dict[str, Any]:
    """周期扫描：识别红灯/未达标并去重（同一周期+地市+指标+原因只保留一条未处理预警）。"""
    reds = identify_red_light(period_id)["data"]["items"]
    now = dt.datetime.now().isoformat(timespec="seconds")
    created, deduped = 0, 0
    with connect() as conn:
        for r in reds:
            reason = "红灯"
            exists = conn.execute(
                "SELECT 1 FROM alert_record WHERE period_id=? AND city_id=? AND metric_id=? AND reason=? AND status='未处理'",
                (period_id, r["city_id"], r["metric_id"], reason),
            ).fetchone()
            if exists:
                deduped += 1
                continue
            alert_id = f"ALERT-{uuid.uuid4().hex[:8].upper()}"
            level = "高" if r["rank"] >= 6 else "中"
            conn.execute(
                "INSERT INTO alert_record VALUES (?,?,?,?,?,?,?,?)",
                (alert_id, period_id, r["city_id"], r["metric_id"], level, reason, "未处理", now),
            )
            created += 1
        items = rows_to_dicts(conn.execute(
            "SELECT * FROM alert_record WHERE period_id=? ORDER BY created_at DESC", (period_id,)
        ).fetchall())
    return {"success": True, "data": {"period_id": period_id, "created": created,
                                      "deduped": deduped, "items": items}}


def generate_report(period_id: str = CURRENT_PERIOD) -> dict[str, Any]:
    """自动生成周期分析报告（Markdown），数字全部来自后端计算结果。"""
    summary = get_period_summary(period_id)["data"]["items"]
    reds = identify_red_light(period_id)["data"]["items"]
    diag = diagnose_city(period_id)["data"]["diagnoses"]
    lines = [
        f"# NetBuddy 网络质量周期分析报告（{period_id}）",
        "",
        "> 教学模拟数据，所有数字来自确定性规则引擎 RULE-V1.0",
        "",
        "## 一、总体情况",
        f"本期共 {len(summary)} 项指标，红灯合计 {len(reds)} 项。",
        "",
        "## 二、指标汇总",
        "| 指标 | 达标地市数 | 红灯地市数 | 达标率 |",
        "| --- | --- | --- | --- |",
    ]
    for i in summary:
        lines.append(f"| {i['metric_name']} | {i['met_city_count']}/{i['city_count']} | {i['red_city_count']} | {i['met_rate_pct']}% |")
    lines += ["", "## 三、红灯与短板诊断"]
    if not diag:
        lines.append("本期无红灯指标。")
    for d in diag:
        f = d["fact"]
        lines.append(f"- **{d['city_name']} / {d['metric_name']}**：实际值 {f['actual_value']}，红灯阈值 {f['red_threshold']}，排名第 {f['rank']}。（事实：{d['analysis']}；建议：{d['suggestion']}）")
    lines += ["", "## 四、整改建议", "以上红灯问题建议生成待审核工单，经责任部门与授权人员人工确认后进入整改流程。"]
    markdown = "\n".join(lines)

    from .config import REPORT_DIR
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    file_path = REPORT_DIR / f"report_{period_id}.md"
    file_path.write_text(markdown, encoding="utf-8")
    return {"success": True, "data": {"period_id": period_id, "markdown": markdown,
                                      "file": str(file_path), "red_count": len(reds)}}


def draft_work_order(
    period_id: str = CURRENT_PERIOD,
    city_id: str = "C002",
    metric_id: str = "M004",
    require_human_confirmation: bool = True,
    actor: str = "student",
    role: str = "analyst",
) -> dict[str, Any]:
    """生成待审核工单草稿；未人工确认不得正式提交。"""
    ok, msg = check_write_permission(role, require_human_confirmation)
    if not ok:
        return {"success": False, "error_code": "HUMAN_CONFIRMATION_REQUIRED", "message": msg}
    q = query_metric(period_id, metric_id, city_id)
    if not q["success"]:
        return q
    item = q["data"]["items"][0]
    with connect() as conn:
        city_row = conn.execute("SELECT city_name FROM city_info WHERE city_id=?", (city_id,)).fetchone()
    city_name = city_row["city_name"] if city_row else city_id
    draft = {
        "work_order_id": f"WO-{uuid.uuid4().hex[:8].upper()}",
        "period_id": period_id, "city_id": city_id, "city_name": city_name,
        "metric_id": metric_id, "metric_name": item["metric_name"],
        "problem_type": "指标红灯" if item["is_red"] else ("未达标" if not item["is_met"] else "关注"),
        "problem_desc": f"{city_name} {period_id} {item['metric_name']} 实测 {item['actual_value']}，达标率 {item['attainment_rate_pct']}%，排名第 {item['rank']}。",
        "suggestion": "请责任部门核查原因并制定整改措施；AI 生成内容仅为待审核建议。",
        "responsible_dept": "待人工指派",
        "deadline": None,
        "status": "待审核",
        "human_confirmed": False,
        "require_human_confirmation": True,
    }
    audit(actor, role, "draft_work_order", draft["work_order_id"], city_name + "/" + item["metric_name"])
    return {"success": True, "data": {"draft": draft,
                                      "message": "工单草稿已生成，需人工修改确认后方可正式提交"}}


def list_work_orders() -> dict[str, Any]:
    with connect() as conn:
        items = rows_to_dicts(conn.execute("SELECT * FROM work_order ORDER BY work_order_id").fetchall())
    return {"success": True, "data": {"items": items}}


def list_audit_logs(limit: int = 50) -> dict[str, Any]:
    with connect() as conn:
        items = rows_to_dicts(conn.execute("SELECT * FROM audit_log ORDER BY log_id DESC LIMIT ?", (limit,)).fetchall())
    return {"success": True, "data": {"items": items}}


BUSINESS_TOOLS = {
    "diagnose_city": diagnose_city,
    "draft_work_order": draft_work_order,
}
