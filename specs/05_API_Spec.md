# API Spec

| 项 | 值 |
| --- | --- |
| 文档版本 | V1.0 |
| 对应模板 | `05_API_Spec模板.md` |
| 对应模块 | 模块 12（Tools/API）、模块 19（前后端联调） |
| 实现位置 | `backend/app/main.py`、`backend/app/tools.py`、`backend/app/business.py` |
| 基础路径 | `http://127.0.0.1:8000`（FastAPI，文档 `/docs`） |
| 规则版本 | RULE-V1.0 |

## 接口名称、Method、Path、用途

| 编号 | 接口名称 | Method | Path | 用途 |
| --- | --- | --- | --- | --- |
| API-01 | 健康检查 | GET | `/health` | 服务可用性探测 |
| API-02 | 首页 | GET | `/` | 返回 `frontend/index.html` 或后端运行提示 |
| API-03 | 元信息查询 | GET | `/api/meta` | 返回竞赛、周期、地市、指标字典（前端筛选器） |
| API-04 | 元数据播种 | POST | `/api/data/seed` | 播种字典/规则/工单样例并导入 256 条标准结果 |
| API-05 | 原始数据导入 | POST | `/api/data/ingest-raw` | 字段集 A/B 导入、清洗、异常隔离与质量报告 |
| API-06 | 智能问数 | POST | `/api/agent/chat` | 自然语言问数，返回答案、结构化数据与执行步骤 |
| API-07 | 指标排名 | POST | `/api/metrics/ranking` | 单指标地市排名 |
| API-08 | 红灯识别 | GET | `/api/metrics/red-light` | 按指标专属红灯阈值识别红灯 |
| API-09 | 周期汇总 | GET | `/api/metrics/summary` | 各指标达标地市数、红灯地市数、达标率 |
| API-10 | 趋势环比 | GET | `/api/metrics/trend` | 当前周期 vs 上一周期环比变化 |
| API-11 | 指标明细 | GET | `/api/metrics/query` | 指定周期/指标（可限定地市）的实测值与达标情况 |
| API-12 | 短板诊断 | GET | `/api/diagnostics` | 输出事实/分析/建议与证据来源 |
| API-13 | 预警扫描 | POST | `/api/alerts/scan` | 周期扫描、去重、分级并写入 `alert_record` |
| API-14 | 预警列表 | GET | `/api/alerts` | 查询指定周期预警记录 |
| API-15 | 报告生成 | POST | `/api/report/generate` | 基于后端计算结果生成 Markdown 报告 |
| API-16 | 工单列表 | GET | `/api/work-orders` | 查询工单表记录 |
| API-17 | 工单草稿 | POST | `/api/work-orders/draft` | 生成待审核工单草稿（须人工确认） |
| API-18 | 审计日志 | GET | `/api/audit` | 查询最近 50 条审计记录 |
| API-19 | 任务列表 | GET | `/api/tasks` | 查询最近 50 条 Agent 任务摘要 |

## 请求参数和校验规则

| 编号 | 请求参数 | 校验规则 |
| --- | --- | --- |
| API-01/02/03/04/05 | 无 | — |
| API-06 | JSON Body `ChatRequest`: `question: str`(必填), `role: str='analyst'`, `actor: str='student'`, `period_id?: str`, `metric_id?: str` | `question` 非空；`role ∈ {viewer, analyst, admin}`；显式 `period_id`/`metric_id` 覆盖意图解析结果 |
| API-07 | JSON Body `RankingRequest`: `period_id: str='P2026-12'`, `metric_id: str='M001'` | `period_id` 存在于 `competition_period`；`metric_id` 存在于 `metric_rule(RULE-V1.0)` |
| API-08 | Query `period_id='P2026-12'`, `metric_id?: str` | `metric_id` 非空时须在 `metric_rule` 中 |
| API-09 | Query `period_id='P2026-12'` | 存在周期编码 |
| API-10 | Query `period_id='P2026-12'`, `metric_id='M001'`, `city_id?: str` | `metric_id` 存在；`period_id` 在 `competition_period.sequence` 排序链中；`city_id` 存在 |
| API-11 | Query `period_id='P2026-12'`, `metric_id='M001'`, `city_id?: str` | 同 API-10；`city_id` 指定后无数据返回 `INVALID_PARAMETER` |
| API-12 | Query `period_id='P2026-12'`, `city_id?: str` | `period_id` 有效；`city_id` 可选过滤 |
| API-13 | Query `period_id='P2026-12'` | `period_id` 有效 |
| API-14 | Query `period_id='P2026-12'` | `period_id` 有效 |
| API-15 | JSON Body `ReportRequest`: `period_id='P2026-12'` | `period_id` 有效 |
| API-17 | JSON Body `WorkOrderDraftRequest`: `period_id='P2026-12'`, `city_id='C002'`, `metric_id='M004'`, `require_human_confirmation: bool=True`, `actor='student'`, `role='analyst'` | `role` 具备 `write` 权限；`require_human_confirmation` 必须为 `true`；`city_id`/`metric_id`/`period_id` 有效 |

数据范围校验：`metric_id` 仅允许 `M001~M008`；`city_id` 仅允许 `C001~C008`；`period_id` 仅允许 `P2026-09~P2026-12`。周期格式不合规返回 `INVALID_PARAMETER`，不编造结果。

## 返回结构

统一成功契约：`{"success": true, "data": {...}, "meta": {...}}`（工具/指标类接口）；Agent 接口返回 `{success, task_id, intent, answer, data, steps}`。

| 编号 | 返回 `data` 结构 |
| --- | --- |
| API-01 | `{"status":"ok","service":"netbuddy-backend","version":"1.0.0"}` |
| API-03 | `{"competition":[],"periods":[],"cities":[],"metrics":[]}` |
| API-04 | `{"metadata":{"competition":1,"period":4,"city":8,"metric":8,"rule":8,"work_order":5},"results":{"batch_id":"IMP-STD-...","rows":256}}` |
| API-05 | `{"reports":[{"file":"03_...字段集A.xlsx","total":64,"good":64,"bad":0,"anomalies":[]}, ...]}` |
| API-06 | 见 `specs/04_Agent_Spec.md`；`data` 为工具原始返回，`steps` 为执行轨迹 |
| API-07 | `{"period_id":"P2026-12","metric_id":"M001","ranking":[{"city_id","city_name","metric_id","metric_name","period_id","actual_value","attainment_rate_pct","is_met","is_red","rank","direction","challenge_value","red_threshold"}]}` |
| API-08 | `{"period_id":"P2026-12","red_count":2,"items":[{"period_id","city_id","city_name","metric_id","metric_name","actual_value","red_threshold","direction","rank"}]}` |
| API-09 | `{"period_id":"P2026-12","items":[{"metric_id","metric_name","city_count","met_city_count","red_city_count","met_rate_pct"}]}` |
| API-10 | `{"metric_id","current_period","previous_period","items":[{"city_id","city_name","current_period","current_value","previous_period","previous_value","delta","delta_pct","available"}]}` |
| API-11 | `{"items":[...同 ranking 元素...],"count":8}` |
| API-12 | `{"period_id","city_id","summary":[...],"diagnoses":[{"city_id","city_name","metric_id","metric_name","fact":{...},"analysis","suggestion","evidence_source"}]}` |
| API-13 | `{"period_id","created":2,"deduped":0,"items":[{"alert_id","period_id","city_id","metric_id","alert_level","reason","status","created_at"}]}` |
| API-14 | `{"items":[alert_record 行]}` |
| API-15 | `{"period_id":"P2026-12","markdown":"...","file":"reports/report_P2026-12.md","red_count":2}` |
| API-16 | `{"items":[work_order 行]}` |
| API-17 | `{"draft":{"work_order_id":"WO-...","period_id","city_id","city_name","metric_id","metric_name","problem_type","problem_desc","suggestion","responsible_dept":"待人工指派","deadline":null,"status":"待审核","human_confirmed":false,"require_human_confirmation":true},"message":"工单草稿已生成，需人工修改确认后方可正式提交"}` |
| API-18 | `{"items":[audit_log 行，按 log_id DESC LIMIT 50]}` |
| API-19 | `{"items":[{"task_id","user_query","role","status","created_at"}，LIMIT 50]}` |

工具类接口 `meta`：`{"tool":"<工具名>","rule_version":"RULE-V1.0","source":"metric_result + metric_rule"}`。

**验收基准示例**：`POST /api/metrics/ranking` 传 `{"period_id":"P2026-12","metric_id":"M001"}` 时第 1 名为 C市（99.55，达标率 101.07%），共 8 个地市；`GET /api/metrics/red-light?period_id=P2026-12` 返回 `red_count=2`（D市 M002 74.34、D市 M004 0.656）；`GET /api/metrics/summary?period_id=P2026-12` 达标地市合计 21。

## 错误码

| 错误码 | 触发条件 | 返回形态 |
| --- | --- | --- |
| `INVALID_PARAMETER` | metric_id / city_id / period_id 不存在或无数据 | `{"success":false,"error_code":"INVALID_PARAMETER","message":"..."}` |
| `NO_DATA` | 指定周期+指标无 `metric_result` 行 | `{"success":false,"error_code":"NO_DATA","message":"..."}` |
| `NEED_CLARIFICATION` | 问数缺少必要参数 | `success=false`，附 `missing_fields` |
| `UNSUPPORTED_INTENT` | 问题类型不在支持集合内 | `success=false`，提示支持范围 |
| `FORBIDDEN` | 未知角色、越权工具或写权限不足 | `success=false`，写审计日志 |
| `HUMAN_CONFIRMATION_REQUIRED` | `require_human_confirmation=false` 或角色无写权限时请求工单草稿 | `{"success":false,"error_code":"HUMAN_CONFIRMATION_REQUIRED","message":"..."}` |
| `TOOL_NOT_FOUND` / `TOOL_EXCEPTION` | 工具未注册 / 工具执行抛异常 | 记入 `agent_task.steps`，终止执行 |

HTTP 层错误：FastAPI 对请求体字段校验失败自动返回 422；业务错误统一以 HTTP 200 + `success=false` + `error_code` 表达，便于前端统一处理。

## 权限与审计

- 角色由 `role` 参数传入（`viewer` / `analyst` / `admin`），默认 `analyst`；`actor` 默认 `student`。
- `viewer` 仅能使用 5 个只读工具；`analyst`/`admin` 可用全部 7 项，且写操作必须 `require_human_confirmation=true`。
- 审计记录：`security.audit(actor, role, action, target, detail)` 写 `audit_log`；已覆盖 `agent_chat`（API-06）与 `draft_work_order`（API-17），可由 `GET /api/audit` 查询。
- 当前 MVP 使用 `CORSMiddleware(allow_origins=["*"])`，仅适用于教学本地环境；生产须收敛为白名单并启用身份认证。
- 数据范围权限（`city_info.data_scope`、`ROLE_DATA_SCOPE`）预留，尚未行级过滤；不得在 API、日志或审计明细中返回模型密钥。
