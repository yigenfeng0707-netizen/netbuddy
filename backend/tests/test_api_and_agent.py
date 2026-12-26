"""API、Tool、Agent、安全与端到端测试（模块21/22）。"""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_ranking_api():
    r = client.post("/api/metrics/ranking", json={"period_id": "P2026-12", "metric_id": "M001"})
    assert r.status_code == 200
    data = r.json()["data"]["ranking"]
    assert len(data) == 8
    assert [x["rank"] for x in data] == list(range(1, 9))


def test_red_light_api():
    r = client.get("/api/metrics/red-light?period_id=P2026-12")
    assert r.status_code == 200
    assert r.json()["data"]["red_count"] == 2


def test_summary_api():
    r = client.get("/api/metrics/summary?period_id=P2026-12")
    assert r.status_code == 200
    items = r.json()["data"]["items"]
    assert len(items) == 8
    assert sum(i["met_city_count"] for i in items) == 21


def test_agent_chat_ranking():
    r = client.post("/api/agent/chat", json={"question": "查询P2026-12各地市网络覆盖率排名"})
    body = r.json()
    assert body["success"] is True
    assert body["intent"]["intent"] == "ranking_query"
    assert len(body["steps"]) >= 2


def test_agent_missing_param_clarifies():
    r = client.post("/api/agent/chat", json={"question": "查询排名"})
    body = r.json()
    assert body["success"] is False
    assert body["data"]["error_code"] == "NEED_CLARIFICATION"


def test_agent_tool_permission_denied():
    """viewer 只读：允许查询类工具，禁止诊断与写操作（对齐 04_Agent_Spec 权限矩阵）。"""
    from app.security import check_tool_permission
    assert check_tool_permission("viewer", "calculate_ranking")[0] is True
    assert check_tool_permission("viewer", "diagnose_city")[0] is False
    ok, msg = check_tool_permission("viewer", "draft_work_order")
    assert ok is False and "无权" in msg
    r = client.post("/api/work-orders/draft", json={"role": "viewer", "require_human_confirmation": True})
    assert r.json()["success"] is False


def test_work_order_requires_human_confirmation():
    r = client.post("/api/work-orders/draft", json={
        "period_id": "P2026-12", "city_id": "C002", "metric_id": "M004",
        "require_human_confirmation": False,
    })
    assert r.json()["success"] is False
    assert r.json()["error_code"] == "HUMAN_CONFIRMATION_REQUIRED"


def test_report_generation_consistency():
    r = client.post("/api/report/generate", json={"period_id": "P2026-12"})
    body = r.json()
    assert body["success"] is True
    assert "红灯合计 2 项" in body["data"]["markdown"]


def test_alert_scan_dedup():
    r1 = client.post("/api/alerts/scan?period_id=P2026-12")
    r2 = client.post("/api/alerts/scan?period_id=P2026-12")
    assert r1.json()["data"]["created"] == 2
    assert r2.json()["data"]["created"] == 0
    assert r2.json()["data"]["deduped"] == 2


def test_e2e_chain():
    """端到端：元数据 → 问数 → 诊断 → 报告 → 工单 → 审计。"""
    assert client.post("/api/data/seed").json()["success"] is True
    chat = client.post("/api/agent/chat", json={"question": "P2026-12有哪些红灯指标"}).json()
    assert chat["success"] is True and chat["intent"]["intent"] == "red_light_query"
    diag = client.get("/api/diagnostics?period_id=P2026-12").json()
    assert len(diag["data"]["diagnoses"]) == 2
    wo = client.post("/api/work-orders/draft", json={
        "period_id": "P2026-12", "city_id": "C002", "metric_id": "M004",
        "require_human_confirmation": True,
    }).json()
    assert wo["success"] is True and wo["data"]["draft"]["status"] == "待审核"
    assert len(client.get("/api/audit").json()["data"]["items"]) >= 2
