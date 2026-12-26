# NetBuddy 技术架构设计

| 项目 | 内容 |
| --- | --- |
| 文档版本 | V1.0 |
| 对应模块 | 模块 4（智能体系统技术架构设计） |
| 规则版本 | RULE-V1.0 |
| 技术栈 | Python 3、FastAPI、SQLite、Pandas/openpyxl、LangGraph 风格状态机（纯 Python 实现）、Pytest、Docker Compose |

## 1. 六层架构

```
┌─────────────────────────────────────────────────────────────────────┐
│ 1 用户交互层  frontend/index.html（管理驾驶舱、问数、报告、工单页面）      │
└─────────────────────────────┬───────────────────────────────────────┘
                              │ HTTP/JSON（同源 /static 托管或跨域）
┌─────────────────────────────▼───────────────────────────────────────┐
│ 2 应用服务层  backend/app/main.py（FastAPI 路由、请求校验、CORS、静态托管） │
│              backend/app/business.py（诊断、预警、报告、工单草稿）        │
└───────────┬──────────────────────────────────┬──────────────────────┘
            │                                  │
┌───────────▼───────────────┐    ┌──────────────▼──────────────────────┐
│ 3 Agent 层                │    │ 4 工具服务层                         │
│ agent.py（StateGraph 编排）│───▶│ tools.py（TOOL_REGISTRY，5 个只读工具）│
│ intent_parser.py（意图解析）│    │ metric_engine.py（确定性规则引擎）     │
│ security.py（RBAC/白名单） │    │ data_ingest.py（导入/清洗/质量报告）   │
└───────────┬───────────────┘    └──────────────┬──────────────────────┘
            │                                   │
┌───────────▼───────────────────────────────────▼──────────────────────┐
│ 5 数据与知识层  SQLite（db.py / init.sql）：competition、competition_period、│
│   city_info、metric_definition、metric_rule、import_batch、metric_result、 │
│   data_anomaly、work_order、alert_record、audit_log、agent_task           │
│   文件：data/raw/*.xlsx、data/standard/*.xlsx、reports/report_*.md        │
└───────────────────────────────┬───────────────────────────────────────┘
                                │ 仅用于语言理解/文字生成（可选增强）
┌───────────────────────────────▼───────────────────────────────────────┐
│ 6 模型服务层  NETBUDDY_MODEL_API_BASE / MODEL_API_KEY / MODEL_NAME       │
│   兼容 OpenAI API 或经批准内网模型；教学 MVP 不依赖其产数字                │
└───────────────────────────────────────────────────────────────────────┘
```

### 各层职责

| 层 | 职责 | 关键文件 |
| --- | --- | --- |
| 用户交互层 | 竞赛周期筛选、综合指标卡、地市排名、红灯列表、趋势图、智能问数入口、报告与工单页面 | `frontend/index.html` |
| 应用服务层 | 对外 REST API、Pydantic 请求校验、CORS、静态资源挂载；诊断/预警/报告/工单草稿等业务应用编排 | `backend/app/main.py`、`backend/app/business.py` |
| Agent 层 | 意图解析、任务规划、状态流转、步骤记录、工具权限判定、结果忠实性组织 | `backend/app/agent.py`、`backend/app/intent_parser.py`、`backend/app/security.py` |
| 工具服务层 | 原子业务能力封装与确定性计算；多源 Excel 接入与质量校验 | `backend/app/tools.py`、`backend/app/metric_engine.py`、`backend/app/data_ingest.py` |
| 数据与知识层 | 四级业务模型持久化、规则版本、导入批次、异常隔离、审计与任务记录；Excel 数据源与报告文件 | `backend/app/db.py`、`backend/init.sql`、`data/`、`reports/` |
| 模型服务层 | 可选的自然语言理解与文字润色能力；配置全部来自环境变量 | `backend/app/config.py` |

## 2. 模块依赖

依赖方向自上而下，禁止反向依赖与跨层直连数据库：

```
main.py
 ├─ agent.py ──▶ intent_parser.py ──▶ db.py（读取字典）
 │             ├─ security.py ─────▶ config.py、db.py（写审计）
 │             └─ tools.py ────────▶ metric_engine.py、db.py、config.py
 ├─ business.py ─▶ tools.py、security.py、db.py、config.py
 ├─ data_ingest.py ─▶ db.py、config.py
 └─ db.py ────────▶ config.py（DB_PATH）
```

约束：
- `metric_engine.py` 为纯函数模块，只依赖 `config.RULE_VERSION`，不访问数据库、不调用模型。
- `tools.py` 是 Agent 访问数据的唯一通道，所有结果来自 `metric_result + metric_rule`，禁止在工具内伪造数据。
- `config.py` 为全局配置根，路径与安全边界集中管理；`MODEL_API_KEY` 只允许通过环境变量注入。
- `security.py` 提供 `check_tool_permission`、`check_write_permission`、`audit` 三个统一治理入口。

## 3. 数据流

### 3.1 数据接入与计算流

```
data/raw/*.xlsx（字段集A/B）或 data/standard/02_模拟数据包_学员版.xlsx
  → data_ingest.FIELD_MAP 字段映射
  → _normalize_period（周期归一 Pyyyy-MM）、CITY_NAME_TO_ID（地市名→C00x）、_clean_numeric（数值清洗）
  → 校验：周期格式、地市编码、指标编码、数值范围 [0,1000]、主键唯一性
  ├─ 合格 → metric_result（带 import_batch、source_file、data_status='正常'）+ import_batch
  └─ 异常 → data_anomaly（不混入正式结果）+ 质量报告 {total, good, bad, anomalies}
  → metric_engine.compute_period_metric(rows, direction, challenge, red_threshold)
  → 输出 attainment_rate_pct、is_met、is_red、rank
```

`metric_rule` 按 `RULE-V1.0` 提供 direction、challenge_value、red_operator、red_threshold、attainment_formula、rank_order、effective_period，保证规则版本可追溯。

### 3.2 问数请求流

```
POST /api/agent/chat {question, role, actor, period_id?, metric_id?}
  → parse_intent(question) → {intent, confidence, parameters, missing_fields, schema}
  → 缺参/未知意图 → NEED_CLARIFICATION / UNSUPPORTED_INTENT（终止，落 agent_task）
  → _plan_tools(intent, params) → [(tool_name, tool_params), ...]
  → 逐步骤：check_tool_permission(role, tool_name) → TOOL_REGISTRY[tool_name](**params)
  → _answer_from_result(intent, last_result)（仅引用工具返回的 data）
  → _save_task(…, steps_json, result_json) + audit(actor, role, "agent_chat", task_id)
  → 返回 {success, task_id, intent, answer, data, steps}
```

### 3.3 业务闭环流

```
GET /api/diagnostics → diagnose_city：get_period_summary + identify_red_light + analyze_trend
                        → fact / analysis / suggestion / evidence_source
POST /api/alerts/scan → scan_alerts：identify_red_light → 按(周期,地市,指标,'红灯','未处理')去重 → alert_record（高/中分级）
POST /api/report/generate → generate_report：summary + reds + diagnoses → reports/report_{period}.md（数字全部来自工具结果）
POST /api/work-orders/draft → check_write_permission → query_metric 事实 → 待审核草稿 + audit_log（不直接提交）
```

## 4. LLM 与规则引擎的职责边界

| 职责 | 承担方 | 说明 |
| --- | --- | --- |
| 竞赛/周期/指标/地市字典管理 | 数据与知识层 | 结构化数据存储在 SQLite，作为唯一口径来源 |
| 达标率、达标判定、红灯判定、排名、环比 | **确定性规则引擎 `metric_engine.py`** | **必须由程序完成**，大模型不参与、不可覆盖 |
| 意图分类与参数提取 | 教学版由 `intent_parser.py` 词典规则完成；生产增强可由 LLM 承担 | LLM 输出必须符合 `INTENT_SCHEMA`，且参数须回查字典校验 |
| 任务规划与工具选择 | Agent 层按意图映射 `_plan_tools`；复杂场景可由 LLM 规划 | 仅允许白名单工具，参数经校验后执行 |
| 事实数据获取 | 工具服务层 `tools.py` | 结果来自数据库，工具内禁止编造 |
| 分析文字、报告文本、整改建议描述 | LLM 或模板化生成（教学版采用确定性模板） | 只能基于工具结果组织，须区分「事实/分析/建议」，不得虚构原因 |
| 写操作与工单提交 | 应用服务层 + 人工 | AI 仅生成待审核草稿，正式提交必须人工确认 |

原则：**确定性计算归程序，语言理解与文字生成归模型，高风险动作归人工。**

## 5. 执行治理与安全边界

- 配置上限（`config.py`）：`MAX_AGENT_STEPS=8`、`TOOL_TIMEOUT_SECONDS=10`、`MAX_TOOL_RETRIES=2`、`DEFAULT_TOOL_WHITELIST` 7 项。
- 教学版 `agent.py` 为纯 Python 同步状态机，`MAX_AGENT_STEPS` 与工具白名单、异常捕获+步骤中断已生效；异步超时计时与自动重试为配置预留，生产部署时需在异步执行器中落地。
- `security.py`：`ROLE_PERMISSIONS` 定义 `viewer/analyst/admin` 的工具集与写权限；`ROLE_DATA_SCOPE` 与 `city_info.data_scope` 为行级数据范围权限预留，教学版未启用行级过滤。
- 模型配置仅从 `NETBUDDY_MODEL_API_BASE`、`NETBUDDY_MODEL_API_KEY`、`NETBUDDY_MODEL_NAME` 读取，代码中无默认密钥；不得在资源包、日志或审计明细中输出密钥。

## 6. 部署边界

| 部署单元 | 形态 | 边界说明 |
| --- | --- | --- |
| 前端 | 静态文件目录 `frontend/`，由 FastAPI 挂载到 `/static`，`/` 返回 `index.html` | 无独立前端构建服务，教学版同源部署 |
| 后端 API | FastAPI 单进程（uvicorn），监听容器内 8000 端口；`/health` 健康检查 | 教学版 `allow_origins=["*"]`，生产须收敛为白名单 |
| 数据库 | SQLite 文件 `data/netbuddy.db`（由 `NETBUDDY_DB_PATH` 指定） | 单文件持久化，需挂载数据卷；生产可替换为 PostgreSQL |
| 报告输出 | 目录 `reports/`（由 `NETBUDDY_REPORT_DIR` 指定） | 需挂载卷以持久化 `report_{period}.md` |
| 模型服务 | 外部兼容 API 或内网模型，通过环境变量注入 | 网络出站策略由部署环境控制；教学可不配置模型服务而完整运行 |
| 数据源 | `data/raw/`、`data/standard/` 只读挂载 | 全部为虚构教学数据，不接生产系统 |

教学环境与生产环境的差异必须显式声明：SSO、审批流、消息推送、行级数据权限、异步超时/重试、Word/PDF 导出、Token 与响应时间监控均为后续增强项，不属于本 MVP 交付范围。
