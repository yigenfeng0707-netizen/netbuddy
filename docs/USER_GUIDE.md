# NetBuddy 用户使用指南

| 项目 | 内容 |
| --- | --- |
| 文档版本 | V1.0 |
| 适用对象 | 四天实战学员、讲师、验收人员 |
| 规则版本 | RULE-V1.0；当前周期 P2026-12 |
| 数据性质 | 全部虚构教学数据，禁止放入任何真实生产数据、账号或密钥 |

## 1. 环境准备与启动方式

### 1.1 依赖

Python 3.10+，核心依赖：`fastapi>=0.110`、`uvicorn[standard]>=0.27`、`pandas>=2.0`、`openpyxl>=3.1`、`pydantic`（随 FastAPI 安装）；测试依赖 `pytest`。

```bash
pip install "fastapi>=0.110" "uvicorn[standard]>=0.27" "pandas>=2.0" "openpyxl>=3.1" pytest
```

### 1.2 本地启动

在项目根目录 `NetBuddy/` 下执行：

```bash
uvicorn backend.app.main:app --app-dir . --reload --host 127.0.0.1 --port 8000
```

也可切换到 `backend/` 目录执行：

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

启动后：
- 前端页面：`http://127.0.0.1:8000/`（由 FastAPI 挂载 `/static` 并返回 `frontend/index.html`）
- 健康检查：`http://127.0.0.1:8000/health`，期望 `{"status":"ok","service":"netbuddy-backend","version":"1.0.0"}`
- 接口文档：`http://127.0.0.1:8000/docs`

首次启动 `@app.on_event("startup")` 会自动执行 `init_db()`；若 `metric_result` 为空，则自动调用 `seed_metadata()` 与 `ingest_standard_results()`，写入 256 条核心指标结果。

### 1.3 容器启动

```bash
docker build -f deploy/Dockerfile -t netbuddy-backend:latest .
docker run --rm -p 8000:8000 \
  -v "$(pwd)/storage:/app/storage" \
  netbuddy-backend:latest
```

容器默认 `NETBUDDY_DB_PATH=/app/storage/netbuddy.db`、`NETBUDDY_REPORT_DIR=/app/storage/reports`，内置 `/health` 健康检查。

## 2. 环境变量

| 变量 | 默认值 | 用途 |
| --- | --- | --- |
| `NETBUDDY_DB_PATH` | `<BASE_DIR>/data/netbuddy.db` | SQLite 数据库文件路径 |
| `NETBUDDY_REPORT_DIR` | `<BASE_DIR>/reports` | 周期分析报告输出目录 |
| `NETBUDDY_MODEL_API_BASE` | 空字符串 | 模型服务 API Base URL（可选） |
| `NETBUDDY_MODEL_API_KEY` | 空字符串 | 模型服务密钥，仅从环境变量读取，禁止写死 |
| `NETBUDDY_MODEL_NAME` | 空字符串 | 模型名称（可选） |

模型服务三项在教学中可不配置：当前 MVP 的意图解析、答案组织与报告生成均为确定性实现，不依赖外部大模型即可完整运行。常量 `RULE_VERSION=RULE-V1.0`、`CURRENT_PERIOD=P2026-12`、`COMPETITION_ID=COMP-NET-2026` 定义在 `backend/app/config.py`。

## 3. 数据导入

### 3.1 标准数据包（256 条核心结果）

启动自动导入；也可手动重新播种（幂等，`INSERT OR REPLACE`）：

```bash
curl -X POST http://127.0.0.1:8000/api/data/seed
```

来源：`data/standard/02_模拟数据包_学员版.xlsx`，包含竞赛信息、周期信息、地市信息、指标字典、指标规则、指标结果、工单样例等工作表。

### 3.2 原始数据文件接入与清洗

`data/raw/` 下含字段命名不同的多份 Excel：
- `03_本期地市指标数据_字段集A.xlsx`：`统计周期 / 地市名称 / 考评指标编码 / 实测值`
- `04_历史指标数据_字段集B.xlsx`：`周期 / 城市 / 指标ID / 结果值`
- `01_竞赛与周期配置.xlsx`、`02_指标字典与阈值.xlsx`、`05_整改工单样例.xlsx`、`06_数据质量异常样例.xlsx` 为对照与练习材料。

执行导入：

```bash
curl -X POST http://127.0.0.1:8000/api/data/ingest-raw
```

处理规则（与 `data_ingest.py` 一致）：
- 字段映射：`统计周期/周期/period_id → period_id`；`地市名称/城市/city_name → city_name`；`考评指标编码/指标ID/metric_id → metric_id`；`实测值/结果值/actual_value → actual_value`。
- 周期归一：`2026/12月`、`2026-12` 等归一为 `P2026-12`；地市名 `A市~H市` 映射为 `C001~C008`。
- 数值清洗：去除文本噪声；无法解析、缺失、超范围（`<0` 或 `>1000`）均判为异常。
- 分层保存：合格行写 `metric_result`（`data_status='正常'`），异常行写 `data_anomaly`，不混入正式结果。
- 返回质量报告 `{total, good, bad, anomalies}`，并写 `import_batch` 批次记录。

## 4. API 使用

完整契约见 `specs/05_API_Spec.md`。以下为常用调用示例（Windows PowerShell 可用 `Invoke-RestMethod` 替代 `curl`）。

```bash
# 1. 元信息（筛选器选项）
curl http://127.0.0.1:8000/api/meta

# 2. 本期指标汇总
curl "http://127.0.0.1:8000/api/metrics/summary?period_id=P2026-12"

# 3. 单指标排名（正向降序，逆向升序）
curl -X POST http://127.0.0.1:8000/api/metrics/ranking \
  -H "Content-Type: application/json" \
  -d '{"period_id":"P2026-12","metric_id":"M001"}'

# 4. 红灯识别
curl "http://127.0.0.1:8000/api/metrics/red-light?period_id=P2026-12"

# 5. 指标明细查询
curl "http://127.0.0.1:8000/api/metrics/query?period_id=P2026-12&metric_id=M001&city_id=C001"

# 6. 趋势环比
curl "http://127.0.0.1:8000/api/metrics/trend?period_id=P2026-12&metric_id=M004&city_id=C002"

# 7. 智能问数
curl -X POST http://127.0.0.1:8000/api/agent/chat \
  -H "Content-Type: application/json" \
  -d '{"question":"查询本周期A市网络覆盖率","role":"analyst","actor":"student"}'

# 8. 短板诊断 / 预警扫描 / 报告生成 / 工单草稿
curl "http://127.0.0.1:8000/api/diagnostics?period_id=P2026-12"
curl -X POST "http://127.0.0.1:8000/api/alerts/scan?period_id=P2026-12"
curl -X POST http://127.0.0.1:8000/api/report/generate \
  -H "Content-Type: application/json" -d '{"period_id":"P2026-12"}'
curl -X POST http://127.0.0.1:8000/api/work-orders/draft \
  -H "Content-Type: application/json" \
  -d '{"period_id":"P2026-12","city_id":"C002","metric_id":"M004","require_human_confirmation":true,"role":"analyst","actor":"student"}'

# 9. 工单、预警、审计与任务记录
curl http://127.0.0.1:8000/api/work-orders
curl "http://127.0.0.1:8000/api/alerts?period_id=P2026-12"
curl http://127.0.0.1:8000/api/audit
curl http://127.0.0.1:8000/api/tasks
```

**校验基准**：`GET /api/metrics/summary?period_id=P2026-12` 应返回 8 项指标，红合计 2 项（D市 M002 = 74.34 < 75；D市 M004 = 0.656 > 0.6）；`POST /api/metrics/ranking` 查询 `M001` 第 1 名为 C市（99.55，达标率 101.07%）。

## 5. 验收清单

按「功能、数据、Agent、报告、安全、部署」六类自测，详见 `docs/ACCEPTANCE_REPORT.md` 与 `specs/07_Test_Spec.md`。

- [ ] `/health` 返回 ok；首页与 `/docs` 可访问
- [ ] 数据库含 256 条 `metric_result`，`import_batch` 有播种记录
- [ ] `POST /api/data/ingest-raw` 产出质量报告，异常仅进入 `data_anomaly`
- [ ] `M001` 排名与讲师基准一致；逆向指标零值达标率为 100%
- [ ] 五类意图（指标/排名/红灯/趋势/汇总）可正确解析并调用对应工具
- [ ] 缺参返回 `NEED_CLARIFICATION`；非法地市返回 `INVALID_PARAMETER`；`viewer` 问数拒绝 `draft_work_order`
- [ ] `GET /api/diagnostics` 输出事实/分析/建议与 `evidence_source`，无虚构原因
- [ ] `POST /api/alerts/scan` 重复执行时 `deduped>0`、`created=0`
- [ ] `POST /api/report/generate` 生成 `reports/report_P2026-12.md`，数字与汇总接口一致
- [ ] `require_human_confirmation=false` 返回 `HUMAN_CONFIRMATION_REQUIRED`；草稿状态为「待审核」且不直接提交
- [ ] `GET /api/audit`、`GET /api/tasks` 可查到操作与任务记录
- [ ] 运行 `pytest`（`backend/tests/`）全部通过
- [ ] 按 README/本指南可重新启动；环境变量无硬编码密钥

## 6. 教学边界说明

1. 本项目为四天教学的 **MVP 原型**，全部数据为虚构模拟数据，不对应任何真实运营商、地市、用户或生产系统，不得导入真实生产数据。
2. 排名、达标率、红灯判定等关键数值由 `metric_engine.py` 确定性计算，大模型只负责意图理解、任务组织和文字生成；`RULE-V1.0` 为教学模拟规则，不代表生产口径。
3. 工单仅生成**待审核草稿**；正式提交、审批流转、消息推送均为模拟或预留，必须人工确认。
4. 消息推送采用模拟记录；SSO、行级数据权限过滤、Word/PDF 图表导出、异步超时/重试、Token 与响应时间监控看板未在本 MVP 中实现。
5. 模型服务密钥只可通过环境变量提供，任何教学资源、文档、日志和代码中均不得出现真实账号或密钥。
