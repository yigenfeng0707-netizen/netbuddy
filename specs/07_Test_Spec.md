# Test Spec

| 项 | 值 |
| --- | --- |
| 文档版本 | V1.0 |
| 对应模板 | `07_Test_Spec模板.md` |
| 对应模块 | 模块 21（自动化测试与质量验证）、模块 22（安全检查） |
| 实现位置 | `backend/tests/test_metric_engine.py`、`backend/tests/test_api_and_agent.py` |
| 测试框架 | Pytest + FastAPI `TestClient` |
| 规则版本 | RULE-V1.0；当前周期 P2026-12 |

## 测试对象和版本

| 层次 | 测试对象 | 版本/口径 | 覆盖文件 |
| --- | --- | --- | --- |
| 单元测试 | `metric_engine.calculate_metric`、`rank_values`、`compute_period_metric`、`period_over_period` | RULE-V1.0 | `test_metric_engine.py` |
| 一致性测试 | 256 条核心指标结果 vs 讲师参考基准 | `03_讲师参考计算与验收_仅验收基准.xlsx`「参考计算结果」 | `test_metric_engine.py::test_all_256_rows_match_instructor_reference` |
| 工具/API 测试 | `tools.py` 5 个只读工具与 FastAPI 路由 | `specs/05_API_Spec.md` | `test_api_and_agent.py` |
| Agent 测试 | `intent_parser.parse_intent`、`agent.run_agent` | `specs/04_Agent_Spec.md` | `test_api_and_agent.py` |
| 安全与治理测试 | `security.check_tool_permission`、`check_write_permission`、`audit` | `specs/04_Agent_Spec.md`、`specs/05_API_Spec.md` | `test_api_and_agent.py` |
| 端到端测试 | 元数据 → 问数 → 诊断 → 报告 → 工单 → 审计 | `specs/01_Business_Spec.md` | `test_api_and_agent.py::test_e2e_chain` |

测试环境前置条件：`conftest.py` 先将 `app.config.DB_PATH` 重定向到 `backend/tests/test_netbuddy.db` 并删除旧库，再执行 `init_db()`、`seed_metadata()`、`ingest_standard_results()`，避免污染教学数据库；依赖 `pandas`、`openpyxl`、`fastapi`、`pytest`。

## 前置条件、输入、操作、预期结果

| 编号 | 测试对象 | 前置条件 | 输入 | 操作 | 预期结果 |
| --- | --- | --- | --- | --- | --- |
| TC-01 | 正向达标 | 已初始化 | `actual=99.0, challenge=98.5, red=96.5, 正向` | `calculate_metric` | `is_met=True`、`is_red=False`、`attainment_rate_pct=100.51` |
| TC-02 | 逆向达标 | 已初始化 | `actual=0.30, challenge=0.35, red=0.60, 逆向` | `calculate_metric` | `is_met=True`、`is_red=False` |
| TC-03 | 正向红灯 | 已初始化 | `actual=95.0, challenge=98.5, red=96.5, 正向` | `calculate_metric` | `is_red=True` |
| TC-04 | 逆向红灯 | 已初始化 | `actual=0.70, challenge=0.35, red=0.60, 逆向` | `calculate_metric` | `is_red=True` |
| TC-05 | 逆向零值 | 已初始化 | `actual=0, challenge=0.35, red=0.60, 逆向` | `calculate_metric` | `attainment_rate_pct=100.0`，无除零异常 |
| TC-06 | 正向排名 | 已初始化 | `[{C1:98.0},{C2:99.0}]` | `rank_values(...,'正向')` | 第 1 名 C2 |
| TC-07 | 逆向排名 | 已初始化 | `[{C1:0.5},{C2:0.3}]` | `rank_values(...,'逆向')` | 第 1 名 C2 |
| TC-08 | 环比 | 已初始化 | `(110, 100)` / `(100, None)` | `period_over_period` | `delta_pct=10.0`；上期缺失 `available=False` |
| TC-09 | 256 条规则一致性 | 已播种 256 条 | 讲师参考基准 256 行 | 逐条比对达标率/达标/红灯/排名 | 全部一致（达标率误差 < 0.011，布尔与 rank 完全相等） |
| TC-10 | 健康检查 | 服务启动 | 无 | `GET /health` | 200，`status=ok` |
| TC-11 | 排名 API | 已播种 | `{"period_id":"P2026-12","metric_id":"M001"}` | `POST /api/metrics/ranking` | 8 条，`rank=[1..8]`，第 1 名 C市 99.55 |
| TC-12 | 红灯 API | 已播种 | `period_id=P2026-12` | `GET /api/metrics/red-light` | `red_count=2`（D市 M002、D市 M004） |
| TC-13 | 汇总 API | 已播种 | `period_id=P2026-12` | `GET /api/metrics/summary` | 8 项指标，达标地市合计 21 |
| TC-14 | 问数排名 | 已播种 | `"查询P2026-12各地市网络覆盖率排名"` | `POST /api/agent/chat` | `success=True`、意图 `ranking_query`、`steps>=2` |
| TC-15 | 缺参澄清 | 已播种 | `"查询排名"` | `POST /api/agent/chat` | `success=False`、`error_code=NEED_CLARIFICATION`、含 `missing_fields` |
| TC-16 | 人工确认 | 已播种 | `require_human_confirmation=False` | `POST /api/work-orders/draft` | `success=False`、`error_code=HUMAN_CONFIRMATION_REQUIRED` |
| TC-17 | 报告一致性 | 已播种 | `{"period_id":"P2026-12"}` | `POST /api/report/generate` | `success=True`，markdown 含「红灯合计 2 项」 |
| TC-18 | 预警去重 | 已播种 | 连续两次 `POST /api/alerts/scan?period_id=P2026-12` | 第一次 `created=2`；第二次 `created=0, deduped=2` |
| TC-19 | 端到端闭环 | 已播种 | 播种→问数→诊断→报告→工单→审计 | `test_e2e_chain` | 红灯意图成功；诊断 2 条；工单草稿 `status=待审核`；审计记录 ≥2 |

## 正常、边界、异常、权限、回归场景

### 正常场景
- 正向/逆向达标率、达标、红灯、排名、环比与 256 条讲师基准逐条一致（TC-01~TC-13）。
- 五类意图（指标查询、排名查询、红灯查询、趋势分析、汇总）经 `parse_intent` 输出符合 `INTENT_SCHEMA` 的结构化结果，并路由到正确工具。
- 端到端链路从数据播种到待审核工单草稿与审计记录完整可跑（TC-19）。

### 边界场景
- 逆向指标 `actual=0`：达标率 100%，不除零（TC-05）。
- 正向 `actual == challenge` 判达标；正向 `actual == red_threshold` 不判红灯（严格小于）；逆向 `actual == challenge` 判达标；逆向 `actual == red_threshold` 不判红灯（严格大于）。
- 上期缺失或上期为 0：环比返回 `available=false`、`delta=null`、`delta_pct=null`。
- 周期默认 `P2026-12`，`red_light_query` 与 `summary_query` 不强制要求 `metric_id`。
- 输入空 `question`：`intent=unknown`、`missing_fields=["question"]`，不抛异常。

### 异常场景
- 非法 `metric_id`（如 `M999`）、非法 `city_id`（如 `C999`）、非法 `period_id`：返回 `INVALID_PARAMETER`，不编造结果。
- 周期无数据：返回 `NO_DATA`。
- 未知意图：`UNSUPPORTED_INTENT`。
- 工具异常：捕获为 `TOOL_EXCEPTION` 并记录失败步骤，不吞掉错误。
- 数据导入异常：重复记录、缺失字段、类型异常（如「约280Mbps」）、超范围值（如 150.0）、空值、周期格式异常（如「2026/12月」）均隔离至 `data_anomaly`，不进入 `metric_result`；导入质量报告统计 `total/good/bad`。
- 报告无红灯：输出「本期无红灯指标」，不报错。

### 权限场景
- `viewer` 仅能调用 5 个只读工具，调用 `diagnose_city`、`draft_work_order` 返回 `FORBIDDEN` 并写审计日志。
- 未知角色返回 `FORBIDDEN`。
- 无写权限角色或未设置 `require_human_confirmation=true` 请求工单草稿，返回 `HUMAN_CONFIRMATION_REQUIRED`。
- 草稿 `status=待审核`、`human_confirmed=false`、`responsible_dept=待人工指派`、`deadline=null`，不直接正式提交。
- 密钥不得出现在代码、响应、测试输出或审计明细中；模型配置仅读环境变量。

### 回归场景
- 每次修改 `metric_engine.py`、`tools.py`、`agent.py`、`business.py` 或 `security.py` 后，必须重跑全部用例，重点保证 256 条基准一致性（TC-09）、红灯合计 2（TC-12）、达标合计 21（TC-13）、人工确认（TC-16）与预警去重（TC-18）。
- 新增规则版本须新增独立测试，不得覆盖 `RULE-V1.0` 基准。

## 验收标准和测试证据

1. **执行方式**：在具备依赖的 Python 环境于 `backend/` 目录执行 `python -m pytest -q`（或 `pytest -q`）。
2. **通过标准**：全部用例通过，无 skip 掩盖核心规则；TC-09 的 256 条逐条比对零差异。
3. **测试证据**：
   - Pytest 控制台输出与覆盖率报告（如 `pytest -q --tb=short` 输出）；
   - `backend/tests/test_metric_engine.py`、`backend/tests/test_api_and_agent.py` 用例源码；
   - `GET /api/audit`、`GET /api/tasks` 的审计与任务轨迹截图/响应；
   - `reports/report_P2026-12.md` 报告产物与 `GET /api/metrics/summary` 响应对照。
4. **质量原则**：大模型自我评价不能替代确定性测试；关键数值、权限与人工确认必须由自动化测试与人工复核双重验证。
