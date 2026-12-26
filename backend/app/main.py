"""NetBuddy FastAPI 应用入口（模块19/20/24）。"""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import agent as agent_mod
from . import business as biz
from . import data_ingest
from . import tools as tool_mod
from .config import BASE_DIR, CURRENT_PERIOD
from .db import connect, init_db, rows_to_dicts

@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    with connect() as conn:
        n = conn.execute("SELECT COUNT(*) FROM metric_result").fetchone()[0]
    if n == 0:
        data_ingest.seed_metadata()
        data_ingest.ingest_standard_results()
    yield


app = FastAPI(title="NetBuddy Teaching MVP", version="1.0.0",
              description="网络运营智能体四天实战教学原型（虚构模拟数据）",
              lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class RankingRequest(BaseModel):
    period_id: str = CURRENT_PERIOD
    metric_id: str = "M001"


class ChatRequest(BaseModel):
    question: str
    role: str = "analyst"
    actor: str = "student"
    period_id: str | None = None
    metric_id: str | None = None


class ReportRequest(BaseModel):
    period_id: str = CURRENT_PERIOD


class WorkOrderDraftRequest(BaseModel):
    period_id: str = CURRENT_PERIOD
    city_id: str = "C002"
    metric_id: str = "M004"
    require_human_confirmation: bool = True
    actor: str = "student"
    role: str = "analyst"


@app.get("/health")
def health():
    return {"status": "ok", "service": "netbuddy-backend", "version": "1.0.0"}


@app.post("/api/data/seed")
def api_seed():
    meta = data_ingest.seed_metadata()
    return {"success": True, "data": {"metadata": meta, "results": data_ingest.ingest_standard_results()}}


@app.post("/api/data/ingest-raw")
def api_ingest_raw():
    return {"success": True, "data": {"reports": data_ingest.ingest_all_raw()}}


@app.post("/api/agent/chat")
def api_chat(req: ChatRequest):
    return agent_mod.run_agent(req.question, req.role, req.actor, req.period_id, req.metric_id)


@app.post("/api/metrics/ranking")
def api_ranking(req: RankingRequest):
    return tool_mod.calculate_ranking(req.period_id, req.metric_id)


@app.get("/api/metrics/red-light")
def api_red_light(period_id: str = CURRENT_PERIOD, metric_id: str | None = None):
    return tool_mod.identify_red_light(period_id, metric_id)


@app.get("/api/metrics/summary")
def api_summary(period_id: str = CURRENT_PERIOD):
    return tool_mod.get_period_summary(period_id)


@app.get("/api/metrics/trend")
def api_trend(period_id: str = CURRENT_PERIOD, metric_id: str = "M001", city_id: str | None = None):
    return tool_mod.analyze_trend(period_id, metric_id, city_id)


@app.get("/api/metrics/query")
def api_query(period_id: str = CURRENT_PERIOD, metric_id: str = "M001", city_id: str | None = None):
    return tool_mod.query_metric(period_id, metric_id, city_id)


@app.get("/api/diagnostics")
def api_diagnostics(period_id: str = CURRENT_PERIOD, city_id: str | None = None):
    return biz.diagnose_city(period_id, city_id)


@app.post("/api/alerts/scan")
def api_scan_alerts(period_id: str = CURRENT_PERIOD):
    return biz.scan_alerts(period_id)


@app.get("/api/alerts")
def api_alerts(period_id: str = CURRENT_PERIOD):
    with connect() as conn:
        return {"success": True, "data": {"items": rows_to_dicts(
            conn.execute("SELECT * FROM alert_record WHERE period_id=?", (period_id,)).fetchall())}}


@app.post("/api/report/generate")
def api_report(req: ReportRequest):
    return biz.generate_report(req.period_id)


@app.get("/api/work-orders")
def api_work_orders():
    return biz.list_work_orders()


@app.post("/api/work-orders/draft")
def api_work_order_draft(req: WorkOrderDraftRequest):
    return biz.draft_work_order(req.period_id, req.city_id, req.metric_id,
                                req.require_human_confirmation, req.actor, req.role)


@app.get("/api/audit")
def api_audit():
    return biz.list_audit_logs()


@app.get("/api/meta")
def api_meta():
    with connect() as conn:
        return {
            "success": True,
            "data": {
                "competition": rows_to_dicts(conn.execute("SELECT * FROM competition").fetchall()),
                "periods": rows_to_dicts(conn.execute("SELECT * FROM competition_period ORDER BY sequence").fetchall()),
                "cities": rows_to_dicts(conn.execute("SELECT * FROM city_info").fetchall()),
                "metrics": rows_to_dicts(conn.execute("SELECT * FROM metric_definition").fetchall()),
            },
        }


@app.get("/api/tasks")
def api_tasks():
    with connect() as conn:
        return {"success": True, "data": {"items": rows_to_dicts(
            conn.execute("SELECT task_id,user_query,role,status,created_at FROM agent_task ORDER BY created_at DESC LIMIT 50").fetchall())}}


frontend_dir = BASE_DIR / "frontend"
if frontend_dir.exists():
    app.mount("/static", StaticFiles(directory=str(frontend_dir)), name="static")


@app.get("/")
def index():
    idx = frontend_dir / "index.html"
    if idx.exists():
        return FileResponse(str(idx))
    return {"message": "NetBuddy Teaching MVP backend is running. See /docs for API."}
