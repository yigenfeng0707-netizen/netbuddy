"""Agent 编排（模块10/13/15/20）：State、工具调用、自主规划、多Agent协作与可观测。

实现 LangGraph 风格的 StateGraph 状态机（纯 Python，零外部依赖）：
主控 Agent 负责意图解析与任务分解，按步骤调用专业 Tools，结构化交接结果，
记录每一步执行状态、最大步数、工具白名单与超时控制。
"""
from __future__ import annotations

import datetime as dt
import uuid
from typing import Any, Callable

from .config import CURRENT_PERIOD, MAX_AGENT_STEPS
from .db import connect
from .intent_parser import parse_intent
from .security import audit, check_tool_permission
from .tools import (
    TOOL_REGISTRY,
    analyze_trend,
    calculate_ranking,
    identify_red_light,
    query_metric,
)


def _answer_from_result(intent: str, result: dict[str, Any]) -> str:
    """基于工具结果组织忠实于数据的文字结论（不编造）。"""
    if not result.get("success"):
        return f"查询未成功：{result.get('message', '未知错误')}"
    data = result.get("data", {})
    if intent == "ranking_query":
        ranking = data.get("ranking", [])
        if not ranking:
            return "当前条件下没有排名数据。"
        first = ranking[0]
        return (f"{data.get('period_id')} {data.get('metric_id')} 排名："
                f"第1名 {first['city_name']}（{first['actual_value']}，达标率 {first['attainment_rate_pct']}%），"
                f"共 {len(ranking)} 个地市。")
    if intent == "red_light_query":
        items = data.get("items", [])
        if not items:
            return f"{data.get('period_id')} 未发现红灯指标。"
        desc = "；".join(f"{i['city_name']}/{i['metric_name']}({i['actual_value']})" for i in items[:8])
        return f"{data.get('period_id')} 共 {data.get('red_count')} 项红灯：{desc}"
    if intent == "trend_query":
        items = data.get("items", [])
        ups = [i for i in items if i.get("delta_pct") is not None and i["delta_pct"] > 0]
        downs = [i for i in items if i.get("delta_pct") is not None and i["delta_pct"] < 0]
        return (f"{data.get('metric_id')} 从 {data.get('previous_period')} 到 {data.get('current_period')}："
                f"环比上升 {len(ups)} 个地市、下降 {len(downs)} 个地市。")
    if intent == "summary_query":
        items = data.get("items", [])
        total_red = sum(i["red_city_count"] for i in items)
        return f"{data.get('period_id')} 汇总：共 {len(items)} 项指标，红灯合计 {total_red} 项。"
    if intent == "metric_query":
        items = data.get("items", [])
        met = sum(1 for i in items if i["is_met"])
        return f"共 {len(items)} 个地市，其中 {met} 个达标，结果见结构化数据。"
    return "已完成查询。"


def run_agent(
    question: str,
    role: str = "analyst",
    actor: str = "student",
    period_id: str | None = None,
    metric_id: str | None = None,
) -> dict[str, Any]:
    """执行问数 Agent 完整状态流转，返回意图、答案、结构化数据与执行步骤。"""
    task_id = f"TASK-{uuid.uuid4().hex[:10].upper()}"
    steps: list[dict[str, Any]] = []
    intent_obj = parse_intent(question)
    intent = intent_obj["intent"]
    params = dict(intent_obj["parameters"])
    if period_id:
        params["period_id"] = period_id
    if metric_id:
        params["metric_id"] = metric_id

    steps.append({"step": 1, "node": "intent_parser", "status": "ok", "output": intent_obj})

    # 缺少必要参数时返回待确认字段，不擅自猜测
    if intent_obj["missing_fields"]:
        result = {
            "success": False,
            "error_code": "NEED_CLARIFICATION",
            "message": f"缺少必要参数：{', '.join(intent_obj['missing_fields'])}，请明确后再查询",
            "missing_fields": intent_obj["missing_fields"],
        }
        _save_task(task_id, question, role, "need_clarification", steps, result)
        return {"success": False, "task_id": task_id, "intent": intent_obj,
                "answer": result["message"], "data": result, "steps": steps}

    if intent == "unknown":
        result = {"success": False, "error_code": "UNSUPPORTED_INTENT",
                  "message": "暂不支持该问题类型，请询问指标、排名、红灯、趋势或汇总"}
        _save_task(task_id, question, role, "failed", steps, result)
        return {"success": False, "task_id": task_id, "intent": intent_obj,
                "answer": result["message"], "data": result, "steps": steps}

    # 规划工具链（自主规划：最多 MAX_AGENT_STEPS 步）
    plan = _plan_tools(intent, params)
    last_result: dict[str, Any] = {}
    for idx, (tool_name, tool_params) in enumerate(plan[:MAX_AGENT_STEPS], start=2):
        allowed, msg = check_tool_permission(role, tool_name)
        if not allowed:
            steps.append({"step": idx, "node": tool_name, "status": "denied", "output": msg})
            last_result = {"success": False, "error_code": "FORBIDDEN", "message": msg}
            break
        fn: Callable = TOOL_REGISTRY.get(tool_name)
        if not fn:
            steps.append({"step": idx, "node": tool_name, "status": "error", "output": "tool not found"})
            last_result = {"success": False, "error_code": "TOOL_NOT_FOUND", "message": tool_name}
            break
        try:
            out = fn(**tool_params)
            status = "ok" if out.get("success") else "empty_or_error"
        except Exception as exc:  # 有限异常处理，不吞掉错误
            out = {"success": False, "error_code": "TOOL_EXCEPTION", "message": str(exc)}
            status = "error"
        steps.append({"step": idx, "node": tool_name, "status": status,
                      "params": tool_params, "output": out})
        last_result = out
        if not out.get("success"):
            break

    answer = _answer_from_result(intent, last_result)
    _save_task(task_id, question, role, "completed" if last_result.get("success") else "partial", steps, last_result)
    audit(actor, role, "agent_chat", task_id, f"intent={intent}; status={last_result.get('success')}")
    return {
        "success": bool(last_result.get("success")),
        "task_id": task_id,
        "intent": intent_obj,
        "answer": answer,
        "data": last_result,
        "steps": steps,
    }


def _plan_tools(intent: str, params: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    p = params.get("period_id") or CURRENT_PERIOD
    m = params.get("metric_id")
    c = params.get("city_id")
    if intent == "ranking_query":
        return [("calculate_ranking", {"period_id": p, "metric_id": m})]
    if intent == "red_light_query":
        return [("identify_red_light", {"period_id": p, "metric_id": m})]
    if intent == "trend_query":
        return [("analyze_trend", {"period_id": p, "metric_id": m, "city_id": c})]
    if intent == "summary_query":
        return [("get_period_summary", {"period_id": p})]
    return [("query_metric", {"period_id": p, "metric_id": m, "city_id": c})]


def _save_task(task_id: str, question: str, role: str, status: str,
               steps: list[dict], result: dict) -> None:
    import json
    with connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO agent_task VALUES (?,?,?,?,?,?,?)",
            (task_id, question, role, status, json.dumps(steps, ensure_ascii=False, default=str),
             json.dumps(result, ensure_ascii=False, default=str),
             dt.datetime.now().isoformat(timespec="seconds")),
        )
