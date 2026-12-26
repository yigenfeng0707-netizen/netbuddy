# NetBuddy 产品需求文档（PRD）

| 项目 | 内容 |
| --- | --- |
| 项目名称 | NetBuddy 网络运营智能体（教学 MVP） |
| 文档版本 | V1.0 |
| 适用竞赛 | COMP-NET-2026（2026年网络质量提升竞赛，教学模拟） |
| 规则版本 | RULE-V1.0，生效起点 P2026-09 |
| 当前周期 | P2026-12；上一周期 P2026-11 |
| 数据性质 | 全部为虚构教学数据，不对应任何真实运营商、地市、用户或生产系统 |
| 对应模块 | 模块 2（PRD 生成）、模块 3（功能清单与页面原型） |

## 1. 业务目标

网络质量指标竞赛考评的数据分散在月度 Excel、历史报表和多套业务系统中，存在字段命名不统一、人工归集耗时、达标率/红灯/排名依赖手工计算、报告编制周期长、问题派单与整改跟踪链路长等问题。

NetBuddy 围绕「智能问数—规则计算—AI分析—预警—报告—工单预填—整改跟踪」闭环，建设面向网络运营人员的可运行智能体原型，达成以下目标：

1. **数据口径统一**：将字段集 A/B 等多源 Excel 归一到竞赛—周期—指标—地市四级模型，异常数据分层隔离，入库批次可追溯。
2. **计算确定性**：达标率、达标判定、红灯判定、排名、环比一律由 `metric_engine.py` 确定性计算，规则版本 `RULE-V1.0` 可复核，大模型不参与数值计算。
3. **自然语言问数**：用户以中文提问，Agent 解析意图与参数，调用受控工具获取结构化数据，并给出忠实于计算结果的文字结论。
4. **分析与业务闭环**：基于事实数据输出短板诊断、周期预警、报告草稿与待审核工单草稿；任何写操作必须经人工确认。
5. **工程可验证**：具备权限控制、审计日志、自动化测试与标准化部署说明，满足四天教学验收。

## 2. 用户角色与权限

角色通过请求体 `role` 传入，权限矩阵与 `backend/app/security.py` 保持一致；`actor` 用于审计记录。

| 角色 | 定位 | 可用工具 | 写操作 | 数据范围 |
| --- | --- | --- | --- | --- |
| `viewer` | 只读浏览/查询人员 | `query_metric`、`calculate_ranking`、`identify_red_light`、`analyze_trend`、`get_period_summary` | 禁止 | 全部模拟地市可读；`city_info.data_scope` 预留范围收敛 |
| `analyst` | 网络分析人员（默认） | `DEFAULT_TOOL_WHITELIST` 全部 7 项（含 `diagnose_city`、`draft_work_order`） | 允许，但必须 `require_human_confirmation=true` | 同上 |
| `admin` | 系统管理员 | 同 `analyst` | 同 `analyst` | 同上 |

权限要点：
- 未知角色一律拒绝，返回 `FORBIDDEN`，并写入审计日志。
- `viewer` 调用 `draft_work_order` 等在白名单之外的工具时，Agent 在规划阶段即终止并记录 `denied` 步骤。
- `ROLE_DATA_SCOPE` 与 `city_info.data_scope` 为数据范围权限预留字段，教学 MVP 未启用行级过滤，须在安全边界说明中明确。
- 所有写操作与关键交互记录至 `audit_log`（actor、role、action、target、detail、created_at）。

## 3. 功能需求（功能清单）

| 编号 | 功能模块 | 功能点 | 对应实现 | 优先级 |
| --- | --- | --- | --- | --- |
| F01 | 数据管理 | 元数据播种：竞赛/周期/地市/指标字典/规则/工单样例入库 | `data_ingest.seed_metadata()`、`POST /api/data/seed` | P0 |
| F02 | 数据管理 | 标准数据包 256 条指标结果导入并生成导入批次 | `data_ingest.ingest_standard_results()` | P0 |
| F03 | 数据管理 | 多源 Excel 字段映射（字段集 A/B）、类型转换、周期归一、异常识别与隔离 | `data_ingest.ingest_raw_excel()`、`POST /api/data/ingest-raw` | P0 |
| F04 | 数据管理 | 导入批次记录与数据质量报告（总行数/合格/异常/异常明细） | `import_batch`、`data_anomaly` 表 | P0 |
| F05 | 指标计算 | 正向/逆向达标率、达标判定、红灯判定、单指标排名、环比 | `metric_engine.py`、`RULE-V1.0` | P0 |
| F06 | 元信息查询 | 竞赛、周期、地市、指标字典查询，供前端筛选器使用 | `GET /api/meta` | P0 |
| F07 | 智能问数 | 自然语言意图解析（指标/排名/红灯/趋势/对比/汇总），参数提取与 JSON Schema 校验 | `intent_parser.parse_intent()` | P0 |
| F08 | 智能问数 | 缺参澄清、非法参数业务报错、不编造结果 | `agent.py` `NEED_CLARIFICATION` / `UNSUPPORTED_INTENT` | P0 |
| F09 | 智能问数 | 状态机编排、工具选择、执行步骤记录、任务持久化 | `agent.run_agent()`、`agent_task` 表 | P0 |
| F10 | 工具服务 | 5 个只读业务工具：`query_metric`、`calculate_ranking`、`identify_red_light`、`analyze_trend`、`get_period_summary` | `tools.py`、`TOOL_REGISTRY` | P0 |
| F11 | 指标看板 | 周期汇总、单指标排名、红灯列表、指标明细、趋势环比 | `GET /api/metrics/*`、`POST /api/metrics/ranking` | P0 |
| F12 | 智能分析 | 五层诊断（现状/排名/指标/短板/趋势），区分事实、分析、建议，附证据来源 | `business.diagnose_city()`、`GET /api/diagnostics` | P1 |
| F13 | 周期预警 | 周期扫描、红灯预警生成、按「周期+地市+指标+原因+未处理」去重、分级、历史记录 | `business.scan_alerts()`、`GET /api/alerts` | P1 |
| F14 | 自动报告 | 基于后端计算结果生成周期分析报告（Markdown），含总体情况、指标汇总、红灯短板与整改建议 | `business.generate_report()`、`POST /api/report/generate` | P1 |
| F15 | 工单预填 | 生成待审核工单草稿（地市、指标、问题、证据、建议、状态），写操作人工确认，操作审计 | `business.draft_work_order()`、`POST /api/work-orders/draft`、`GET /api/work-orders` | P1 |
| F16 | 运行治理 | 审计日志查询、任务历史查询、角色与工具白名单校验 | `GET /api/audit`、`GET /api/tasks`、`security.py` | P1 |
| F17 | 部署运维 | 健康检查、静态前端托管、环境变量配置 | `GET /health`、`GET /`、`config.py` | P1 |

## 4. 非功能需求

| 类别 | 要求 |
| --- | --- |
| 数据准确性 | 关键指标计算 100% 由确定性程序完成，与讲师参考计算基准 `03_讲师参考计算与验收_仅验收基准.xlsx` 一致；达标率保留两位小数，环比绝对值保留四位小数 |
| 可追溯性 | 每条结果带 `import_batch`、`source_file`、`data_status`；计算带 `rule_version`；Agent 每步记录 `steps_json`；写操作与问数记录 `audit_log` |
| 安全性 | 模型密钥仅从环境变量读取，禁止硬编码；RBAC + 工具白名单 + 参数校验 + 写操作人工确认；禁止 Prompt 注入越权调用工具；不得将真实生产数据、账号、密钥写入项目 |
| 可用性 | 健康检查 `/health` 返回 `status=ok`；启动自动建表与首次播种；单进程本地可运行 |
| 性能 | 256 条核心数据规模下，单指标查询与排名响应在秒内完成；`MAX_AGENT_STEPS=8`、`TOOL_TIMEOUT_SECONDS=10`、`MAX_TOOL_RETRIES=2` 为执行治理上限 |
| 可测试性 | 规则计算、意图解析、工具契约、Agent 编排、人工确认与安全边界均可由 Pytest 独立验证 |
| 可维护性 | 六层架构解耦；规则参数与阈值配置在数据字典/规则表中，不散落在业务代码；Spec 先行、小步迭代 |
| 教学边界 | 教学 MVP，不等同生产系统；消息推送、审批流、SSO、生产接口均为模拟或预留 |

## 5. 核心流程

### 5.1 主业务闭环

```
多源 Excel（raw / standard）
   → 字段映射与清洗（data_ingest）
   → 异常隔离（data_anomaly）+ 合格入库（metric_result, import_batch）
   → 确定性指标计算（metric_engine, RULE-V1.0）
   → 智能问数 / 指标看板（intent_parser → agent → tools）
   → 短板诊断（business.diagnose_city）
   → 周期预警（business.scan_alerts）+ 自动报告（business.generate_report）
   → 待审核工单草稿（business.draft_work_order）
   → 人工修改确认 → 模拟审批 → 整改状态更新（教学预留）
```

### 5.2 智能问数流程

1. 用户提交 `question`（可选 `role`、`actor`、`period_id`、`metric_id`）。
2. `intent_parser.parse_intent()` 输出 `{intent, confidence, parameters, missing_fields, schema}`。
3. 若 `missing_fields` 非空，返回 `NEED_CLARIFICATION`，不猜测参数；若 `intent=unknown`，返回 `UNSUPPORTED_INTENT`。
4. `agent._plan_tools()` 按意图规划工具链，逐步骤执行 `check_tool_permission()` → `TOOL_REGISTRY` 调用 → 步骤记录。
5. `_answer_from_result()` 仅基于工具返回的 `data` 组织文字结论，不编造数值。
6. 保存 `agent_task` 并写 `audit_log`，返回 `{success, task_id, intent, answer, data, steps}`。

### 5.3 工单与写操作确认流程

1. 调用方提交 `require_human_confirmation=true`（默认值）。
2. `check_write_permission(role, human_confirmed)` 校验角色写权限与人工确认标志；不满足返回 `HUMAN_CONFIRMATION_REQUIRED`。
3. 基于 `query_metric()` 的事实数据生成工单草稿，`status=待审核`、`human_confirmed=false`、`responsible_dept=待人工指派`、`deadline=null`。
4. 写 `audit_log`；草稿不直接正式提交，须人工修改确认后方可进入模拟审批流程。

## 6. MVP 范围

### 6.1 本期交付（MVP）

- 8 地市（C001~C008，A市~H市）、4 周期（P2026-09~P2026-12）、8 指标（M001~M008）、256 条核心指标结果。
- 多源 Excel 导入与清洗、异常隔离与质量报告、SQLite 四级模型与批次/规则追溯。
- 独立确定性指标引擎与 RULE-V1.0 规则集。
- 问数 Agent、意图解析、5 个只读业务工具、执行步骤与任务记录。
- 诊断、预警、报告（Markdown）、待审核工单草稿、RBAC/白名单/审计。
- 前端驾驶舱与主要页面联调、本地/Docker 部署与验收材料。

### 6.2 不在 MVP 内（后续增强）

- 真实 SSO、真实审批流、真实消息推送与内部生产系统对接。
- Word/PDF 图表导出（`generate_report` 当前产出 Markdown 文件 `reports/report_{period}.md`）。
- 行级数据范围权限过滤（`ROLE_DATA_SCOPE` 仅预留结构）。
- 分布式任务队列、流式响应、高并发与容灾、完整 Token/响应时间监控看板。
- 真实生产业务规则与生产数据接入。

## 7. 异常场景与边界

| 场景 | 系统行为 |
| --- | --- |
| 周期/地市/指标编码非法 | 工具返回 `INVALID_PARAMETER` 业务错误，不编造结果 |
| 周期无数据 | 工具返回 `NO_DATA` |
| 缺少必要查询参数 | Agent 返回 `NEED_CLARIFICATION` 与 `missing_fields` 列表 |
| 不支持的问题类型 | `UNSUPPORTED_INTENT`，提示可询问指标、排名、红灯、趋势或汇总 |
| 逆向指标实际值为 0 | 达标率按 100% 处理，避免除零（见 `calculate_metric`） |
| 上期数据缺失或上期为 0 | 环比返回 `available=false`、`delta=null`、`delta_pct=null` |
| Excel 数值混入文本噪声（如「约280Mbps」） | `_clean_numeric` 解析失败 → 异常隔离至 `data_anomaly`，不进正式结果 |
| 周期格式不统一（如「2026/12月」） | `_normalize_period` 归一为 `P2026-12`；无法归一则隔离 |
| 超范围值（<0 或 >1000） | 隔离至 `data_anomaly`，不参与排名 |
| 重复主键（周期+指标+地市） | `INSERT OR REPLACE` 覆盖；导入异常捕获为「引用完整性/重复」 |
| 越权工具调用 / 无写权限 / 未人工确认 | `FORBIDDEN` 或 `HUMAN_CONFIRMATION_REQUIRED`，并写审计日志 |

## 8. 验收标准

1. 可运行：`GET /health` 返回 `status=ok`；启动后自动建表并播种 256 条核心结果。
2. 数据准确：P2026-12 指标汇总与讲师参考基准一致——共 8 项指标、红灯合计 2 项（D市 M002 5G驻留比 74.34 < 75、D市 M004 网络掉线率 0.656 > 0.6）。
3. 规则确定：正向/逆向达标率、达标、红灯、排名、环比全部由 `metric_engine.py` 计算，测试覆盖零值与边界。
4. 问数可用：能识别指标查询、排名、红灯、趋势、汇总五类意图，调用正确工具并返回结构化数据与来源。
5. 闭环可演示：诊断有证据、预警可去重、报告数字与汇总一致、工单仅生成待审核草稿且必须人工确认。
6. 安全与治理：角色权限、工具白名单、人工确认、审计日志生效，密钥不硬编码。
7. 文档与 Spec 一致：PRD、架构、七类 Spec、用户指南、验收清单的字段、规则、接口、错误码相互一致。
