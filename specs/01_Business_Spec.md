# Business Spec

| 项 | 值 |
| --- | --- |
| 文档版本 | V1.0 |
| 对应模板 | `01_Business_Spec模板.md` |
| 对应模块 | 模块 2（业务需求分析与需求工程） |
| 规则版本 | RULE-V1.0 |
| 竞赛/周期 | COMP-NET-2026；当前 P2026-12，上一周期 P2026-11 |
| 数据性质 | 全部为虚构教学数据 |

## 业务目标

围绕「网络质量指标竞赛考评」，建设覆盖「智能问数—规则计算—AI分析—预警—报告—工单预填—整改跟踪」闭环的 NetBuddy 教学 MVP：

1. 统一多源 Excel 字段口径，保证 8 地市 × 8 指标 × 4 周期 = 256 条核心指标结果可导入、可追溯。
2. 以确定性规则引擎计算达标率、达标、红灯、排名与环比，消除人工口径偏差。
3. 支持中文自然语言问数，Agent 基于受控工具返回结构化结果与忠实文字结论。
4. 基于事实数据输出诊断、预警、周期报告与待审核工单草稿；写操作须人工确认。

## 用户角色与权限

以 `role` 参数标识角色，`actor` 用于审计；权限实现见 `backend/app/security.py`，与 `docs/ARCHITECTURE.md` 一致。

| 角色 | 定位 | 工具白名单 | 写操作 | 数据范围 |
| --- | --- | --- | --- | --- |
| `viewer` | 只读查询 | `query_metric`、`calculate_ranking`、`identify_red_light`、`analyze_trend`、`get_period_summary` | 不允许 | 模拟全省范围可读；行级范围过滤预留 |
| `analyst` | 网络分析（默认） | `DEFAULT_TOOL_WHITELIST` 全部 7 项 | 允许，须 `require_human_confirmation=true` | 同上 |
| `admin` | 管理员 | 同 `analyst` | 同 `analyst` | 同上 |

- 未知角色一律拒绝（`FORBIDDEN`），记录审计日志。
- `ROLE_DATA_SCOPE` 与 `city_info.data_scope` 为数据范围权限预留结构，教学 MVP 未启用行级过滤。

## 核心业务流程

1. **数据接入**：`data/raw/` 与 `data/standard/` Excel → 字段映射、周期归一、数值清洗 → 合格写 `metric_result`，异常写 `data_anomaly`，登记 `import_batch` 与质量报告。
2. **指标计算**：按 `metric_rule`（`RULE-V1.0`）读取 direction、challenge_value、red_threshold，由 `metric_engine.py` 一次性计算达标率、达标、红灯、排名。
3. **智能问数**：`parse_intent` → 缺参澄清 → `_plan_tools` → 白名单与权限校验 → `TOOL_REGISTRY` 调用 → 基于工具结果生成答案 → 保存 `agent_task` 与 `audit_log`。
4. **分析诊断**：`diagnose_city` 汇总周期汇总、红灯与环比，按「事实 / 分析 / 建议」输出并附 `evidence_source`。
5. **预警与报告**：`scan_alerts` 按「周期+地市+指标+原因+未处理」去重分级；`generate_report` 仅用后端计算结果生成 Markdown 报告。
6. **工单闭环**：`draft_work_order` 生成待审核草稿（人工确认开关、审计），人工修改确认后进入模拟审批与整改状态更新（教学预留）。

## 业务规则

- 竞赛：COMP-NET-2026；周期：P2026-09、P2026-10、P2026-11、P2026-12（当前 P2026-12，上一周期 P2026-11）；地市：C001~C008（A市~H市）；指标：M001~M008；规则版本：RULE-V1.0，生效周期 P2026-09。
- 正向指标（M001/M002/M003/M008）：达标 `actual >= challenge`；达标率 `actual / challenge × 100%`；红灯 `actual < red_threshold`；排名降序。
- 逆向指标（M004/M005/M006/M007）：达标 `actual <= challenge`；达标率 `challenge / actual × 100%`（`actual=0` 时按 100%）；红灯 `actual > red_threshold`；排名升序。
- 关键数值必须由确定性程序完成，大模型只做意图理解、任务组织和文字生成，不得编造数据或原因。
- 工单提交等写操作必须人工确认；AI 生成内容仅为待审核建议。
- 预警去重：同一 `period_id + city_id + metric_id + reason='红灯' + status='未处理'` 只保留一条；`rank>=6` 分级为「高」，否则为「中」。

## 输入与输出

| 环节 | 输入 | 输出 |
| --- | --- | --- |
| 数据接入 | `data/raw/*.xlsx`、`data/standard/02_模拟数据包_学员版.xlsx` | `metric_result` 256 条、`import_batch`、`data_anomaly`、质量报告 `{total, good, bad, anomalies}` |
| 指标计算 | `(period_id, metric_id)` 对应的 `metric_result` 行 + `metric_rule` | `attainment_rate_pct`、`is_met`、`is_red`、`rank`、`delta`/`delta_pct` |
| 智能问数 | `POST /api/agent/chat {question, role, actor, period_id?, metric_id?}` | `{success, task_id, intent, answer, data, steps}` |
| 诊断 | `GET /api/diagnostics?period_id=&city_id=` | `{summary, diagnoses:[{fact, analysis, suggestion, evidence_source}]}` |
| 预警 | `POST /api/alerts/scan?period_id=` | `{created, deduped, items}` |
| 报告 | `POST /api/report/generate {period_id}` | `{period_id, markdown, file, red_count}` |
| 工单草稿 | `POST /api/work-orders/draft {period_id, city_id, metric_id, require_human_confirmation, actor, role}` | `{draft:{status:'待审核', human_confirmed:false, ...}, message}` 或 `HUMAN_CONFIRMATION_REQUIRED` |

## 异常与边界

| 场景 | 处理 |
| --- | --- |
| 参数缺失（周期/指标不可唯一确定） | 返回 `NEED_CLARIFICATION` 与 `missing_fields`，不猜测 |
| 非法指标/地市/周期编码 | 返回 `INVALID_PARAMETER`，不编造结果 |
| 周期无数据 | 返回 `NO_DATA` |
| 不支持的问题类型 | 返回 `UNSUPPORTED_INTENT` |
| 逆向指标实际值为 0 | 达标率按 100% 处理 |
| 上期缺失或上期为 0 | 环比 `available=false`、`delta=null`、`delta_pct=null` |
| 原始数据异常（周期格式、缺失编码、文本噪声、超范围、重复主键） | 隔离至 `data_anomaly`，不混入 `metric_result` |
| 越权调用工具 / 无写权限 / 未人工确认 | `FORBIDDEN` 或 `HUMAN_CONFIRMATION_REQUIRED`，写 `audit_log` |
| 无红灯 | 预警 `created=0`，报告写「本期无红灯指标」 |

## 验收标准

1. P2026-12 汇总与讲师参考基准一致：8 项指标，达标地市合计 21，红灯合计 2（D市 M002 74.34 < 75；D市 M004 0.656 > 0.6）。
2. P2026-12 M001 排名第 1 名为 C市（99.55，达标率 101.07%），正向降序、逆向升序正确。
3. 五类问数意图（指标/排名/红灯/趋势/汇总）可正确解析、调用工具并忠实作答。
4. 诊断区分事实/分析/建议并附数据来源，不虚构原因；重复扫描预警时 `deduped>0`。
5. 报告数字与汇总接口一致；工单仅产出待审核草稿，关闭人工确认开关即被拒绝。
6. 权限、白名单、人工确认与审计日志可验证；无真实生产数据、账号或密钥。
