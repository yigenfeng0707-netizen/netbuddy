# Data Spec

| 项 | 值 |
| --- | --- |
| 文档版本 | V1.0 |
| 对应模板 | `02_Data_Spec模板.md` |
| 对应模块 | 模块 7（多源数据接入）、模块 8（数据库建模） |
| 实现位置 | `backend/app/data_ingest.py`、`backend/app/db.py`、`backend/init.sql` |
| 存储引擎 | SQLite（默认 `data/netbuddy.db`，`NETBUDDY_DB_PATH` 可覆盖） |
| 规则版本 | RULE-V1.0 |

## 数据对象与来源

| 数据对象（表） | 来源 | 用途 |
| --- | --- | --- |
| `competition` | `data/standard/02_模拟数据包_学员版.xlsx`「竞赛信息」 | 竞赛主数据（COMP-NET-2026） |
| `competition_period` | 同包「周期信息」 | 4 个周期 P2026-09~P2026-12，含 sequence、status |
| `city_info` | 同包「地市信息」 | 8 地市 C001~C008（A市~H市），含 area、city_type、data_scope |
| `metric_definition` | 同包「指标字典」 | 8 指标 M001~M008 的基准值、挑战值、红灯阈值、方向 |
| `metric_rule` | 同包「指标规则」 | RULE-V1.0 规则明细，含 red_operator、attainment_formula、rank_order、effective_period |
| `metric_result` | 同包「指标结果」（256 条）；`data/raw/03_...字段集A.xlsx`、`04_...字段集B.xlsx` 清洗后合格行 | 核心指标实测结果 |
| `import_batch` | 导入程序自动生成 | 导入批次、行数、质量报告 |
| `data_anomaly` | 导入程序异常隔离；`06_数据质量异常样例.xlsx` 为练习样例 | 异常记录，不进入正式结果 |
| `work_order` | 同包「工单样例」；`data/raw/05_整改工单样例.xlsx` | 工单样例与待审核草稿 |
| `alert_record` | `business.scan_alerts` | 周期预警记录 |
| `audit_log` | `security.audit` | 操作审计 |
| `agent_task` | `agent._save_task` | Agent 任务状态、步骤与结果 |

原始数据字段差异（字段集 A/B → 标准字段映射 `FIELD_MAP`）：
- `统计周期` / `周期` / `period_id` → `period_id`
- `地市名称` / `城市` / `city_name` → `city_name`（再映射 `city_id`）
- `考评指标编码` / `指标ID` / `metric_id` → `metric_id`
- `实测值` / `结果值` / `actual_value` → `actual_value`

## 字段定义（字段名/类型/必填/说明/校验）

### competition / competition_period / city_info

| 表.字段 | 类型 | 必填 | 说明 | 校验 |
| --- | --- | --- | --- | --- |
| `competition.competition_id` | TEXT | 是 | 主键，固定 `COMP-NET-2026` | 非空、唯一 |
| `competition.competition_name` | TEXT | 是 | 竞赛名称 | 非空 |
| `competition.business_line` / `description` / `owner` / `status` | TEXT | 否 | 条线、说明、责任方、状态 | 教学模拟值 |
| `competition_period.period_id` | TEXT | 是 | 主键，格式 `Pyyyy-MM` | `^P20\d{2}-(0[1-9]\|1[0-2])$` |
| `competition_period.competition_id` | TEXT | 是 | 外键 → competition | 引用完整性 |
| `competition_period.period_name` | TEXT | 是 | 周期名称 | 非空 |
| `competition_period.start_date` / `end_date` | TEXT | 否 | `YYYY-MM-DD` | 日期格式 |
| `competition_period.sequence` | INTEGER | 否 | 周期顺序（1~4），用于环比定位上一周期 | 升序唯一 |
| `competition_period.status` | TEXT | 否 | 已归档 / 当前 | 当前仅 P2026-12 |
| `city_info.city_id` | TEXT | 是 | 主键，C001~C008 | 非空、唯一 |
| `city_info.city_name` | TEXT | 是 | A市~H市 | 导入时按名称映射为 city_id |
| `city_info.area` / `city_type` / `data_scope` | TEXT | 否 | 片区、类型、数据范围（权限预留） | `data_scope='模拟全省范围'` |

### metric_definition / metric_rule

| 表.字段 | 类型 | 必填 | 说明 | 校验 |
| --- | --- | --- | --- | --- |
| `metric_definition.metric_id` | TEXT | 是 | 主键，M001~M008 | 非空、唯一 |
| `metric_definition.metric_name` | TEXT | 是 | 指标名称 | 非空 |
| `metric_definition.unit` | TEXT | 否 | `%` / `Mbps` / `分钟` / `次/万户` | 与指标字典一致 |
| `metric_definition.direction` | TEXT | 是 | `正向` 或 `逆向` | `CHECK(direction IN ('正向','逆向'))` |
| `metric_definition.baseline_value` | REAL | 否 | 基准值 | 数值 |
| `metric_definition.challenge_value` / `red_threshold` | REAL | 否 | 挑战值 / 红灯阈值 | 正向 `red < challenge`；逆向 `red > challenge` |
| `metric_definition.ranking_rule` / `met_rule` | TEXT | 否 | 方向与达标表达式说明 | 与 `metric_rule` 一致 |
| `metric_rule.rule_version` | TEXT | 是 | 联合主键，固定 `RULE-V1.0` | 非空 |
| `metric_rule.metric_id` | TEXT | 是 | 联合主键，外键 → metric_definition | 引用完整性 |
| `metric_rule.direction` | TEXT | 是 | 正向/逆向 | 与字典一致 |
| `metric_rule.challenge_value` | REAL | 是 | 挑战值 | 数值 |
| `metric_rule.red_operator` | TEXT | 是 | 正向 `<`，逆向 `>` | 与方向匹配 |
| `metric_rule.red_threshold` | REAL | 是 | 红灯阈值 | 数值 |
| `metric_rule.attainment_formula` | TEXT | 是 | `actual/challenge*100` 或 `challenge/actual*100` | 与方向匹配 |
| `metric_rule.rank_order` | TEXT | 是 | 正向 `DESC`，逆向 `ASC` | 与方向匹配 |
| `metric_rule.effective_period` | TEXT | 否 | 生效起点 `P2026-09` | `Pyyyy-MM` |

### metric_result / import_batch / data_anomaly

| 表.字段 | 类型 | 必填 | 说明 | 校验 |
| --- | --- | --- | --- | --- |
| `metric_result.competition_id` | TEXT | 是 | 竞赛编码 | `COMP-NET-2026` |
| `metric_result.period_id` | TEXT | 是 | 联合主键，外键 → competition_period | `Pyyyy-MM` |
| `metric_result.metric_id` | TEXT | 是 | 联合主键，外键 → metric_definition | M001~M008 |
| `metric_result.city_id` | TEXT | 是 | 联合主键，外键 → city_info | C001~C008 |
| `metric_result.actual_value` | REAL | 是 | 实测值 | 非 null，导入校验 `[0, 1000]` |
| `metric_result.source_file` | TEXT | 否 | 来源文件名或 `history` | 追溯用 |
| `metric_result.import_batch` | TEXT | 否 | 外键 → import_batch | 追溯用 |
| `metric_result.data_status` | TEXT | 是 | 默认 `正常` | 异常不入库 |
| `import_batch.batch_id` | TEXT | 是 | 主键，`IMP-STD-<时间戳>` 或 `IMP-RAW-<8位hex>` | 唯一 |
| `import_batch.source_file` / `imported_at` | TEXT | 否 | 源文件与导入时间（ISO） | — |
| `import_batch.row_count` | INTEGER | 否 | 合格行数 | 非负整数 |
| `import_batch.quality_report` | TEXT | 否 | 质量摘要字符串 | — |
| `data_anomaly.anomaly_id` | TEXT | 是 | 主键，`AN-<batch_id>-<序号>` | 唯一 |
| `data_anomaly.batch_id` | TEXT | 否 | 关联导入批次 | — |
| `data_anomaly.anomaly_type` | TEXT | 否 | 周期格式异常/地市编码缺失或非法/指标编码缺失/数值缺失或类型异常/超范围值/引用完整性或重复 | 分类枚举 |
| `data_anomaly.period_id_raw` / `city_id` / `metric_id` / `actual_value_raw` | TEXT | 否 | 原始值快照 | 保留原文 |
| `data_anomaly.problem_desc` / `suggested_handling` | TEXT | 否 | 问题说明与建议处理 | 不自动修复 |

### work_order / alert_record / audit_log / agent_task

| 表.字段 | 类型 | 必填 | 说明 | 校验 |
| --- | --- | --- | --- | --- |
| `work_order.work_order_id` | TEXT | 是 | 主键，如 `WO-2026-001` 或草稿 `WO-<8位hex>` | 唯一 |
| `work_order.period_id` / `city_id` / `metric_id` | TEXT | 否 | 关联周期、地市、指标 | 参照各自字典 |
| `work_order.problem_type` / `problem_desc` / `suggestion` | TEXT | 否 | 问题类型、事实描述、整改建议 | AI 生成内容为待审核建议 |
| `work_order.responsible_dept` / `deadline` | TEXT | 否 | 责任部门与计划期限 | 草稿阶段为 `待人工指派` / `null` |
| `work_order.status` | TEXT | 否 | 待审核 / 待确认 / 处理中 / 已派发 / 已完成 | 草稿默认 `待审核` |
| `work_order.source` | TEXT | 否 | 来源（如 `模拟数据`） | — |
| `work_order.human_confirmed` | INTEGER | 是 | 默认 0；样例工单为 1，草稿为 0 | 0/1 |
| `alert_record.alert_id` | TEXT | 是 | 主键，`ALERT-<8位hex>` | 唯一 |
| `alert_record.period_id` / `city_id` / `metric_id` | TEXT | 否 | 预警对象 | — |
| `alert_record.alert_level` | TEXT | 否 | `高`（rank>=6）/ `中` | 枚举 |
| `alert_record.reason` / `status` / `created_at` | TEXT | 否 | 原因（红灯）/ 未处理 / 创建时间 | 去重键组成部分 |
| `audit_log.log_id` | INTEGER | 是 | 自增主键 | — |
| `audit_log.actor` / `role` / `action` / `target` / `detail` / `created_at` | TEXT | 否 | 审计主体、角色、动作、目标、明细、时间 | 密钥不得写入 detail |
| `agent_task.task_id` | TEXT | 是 | 主键，`TASK-<10位hex>` | 唯一 |
| `agent_task.user_query` / `role` / `status` | TEXT | 否 | 原始问题、角色、completed/partial/need_clarification/failed | — |
| `agent_task.steps_json` / `result_json` | TEXT | 否 | 执行步骤与结果的 JSON 字符串 | 合法 JSON |
| `agent_task.created_at` | TEXT | 否 | 创建时间（ISO） | — |

## 主键与关联

```
competition(competition_id)
  └─< competition_period(period_id, competition_id)
        └─< metric_result(period_id, metric_id, city_id)
metric_definition(metric_id)
  ├─< metric_rule(rule_version, metric_id)
  └─< metric_result(period_id, metric_id, city_id)
city_info(city_id) ──< metric_result(period_id, metric_id, city_id)
import_batch(batch_id) ──< metric_result.import_batch
import_batch(batch_id) ──< data_anomaly.batch_id
```

- `metric_result` 业务唯一键 `(period_id, metric_id, city_id)`，保证同周期同指标同地市唯一。
- `metric_rule` 联合主键 `(rule_version, metric_id)`，支持多版本规则并存。
- 索引：`idx_result_period_metric(period_id, metric_id)`、`idx_result_city(city_id)`。
- `PRAGMA foreign_keys = ON`，所有外键强制引用完整性。

## 数据质量规则

| 规则 | 处理 |
| --- | --- |
| 周期归一 | `_normalize_period` 将 `P2026-12`、`2026-12`、`2026/12月` 归一为 `P2026-12`；无法解析 → 「周期格式异常」隔离 |
| 地市映射 | `CITY_NAME_TO_ID` 将 `A市~H市` 映射为 `C001~C008`；不在字典 → 「地市编码缺失/非法」隔离 |
| 指标编码 | 必须在 `metric_definition` 内；缺失 → 「指标编码缺失」隔离 |
| 数值清洗 | `_clean_numeric` 去文本噪声并转 float；失败 → 「数值缺失或类型异常」隔离 |
| 范围校验 | `0 <= actual_value <= 1000`，超范围 → 「超范围值」隔离，不参与排名 |
| 空值策略 | 空值不得按 0 自动补齐；标注缺失并隔离 |
| 重复/引用完整性 | 主键冲突或外键错误捕获为「引用完整性/重复」异常记录，不混入正式结果 |
| 分层保存 | 原始文件保留在 `data/raw/`；合格数据写 `metric_result`；异常写 `data_anomaly`；批次与质量报告写 `import_batch` |

## 数据版本与追溯

- 规则版本：`RULE-V1.0`，`effective_period=P2026-09`；每次计算在返回 `meta.rule_version` 中标明，讲师参考基准列 `rule_version` 可对照。
- 导入批次：标准导入 `IMP-STD-<YYYYMMDDHHMMSS>`；原始导入 `IMP-RAW-<8位hex>`；每行 `metric_result` 记录 `import_batch` 与 `source_file`。
- 异常批次：`data_anomaly.anomaly_id` 含 `batch_id` 与行序号，可回溯到原始行。
- 计算追溯：`tools.py` 每个工具返回 `meta = {tool, rule_version, source: "metric_result + metric_rule"}`；诊断输出 `evidence_source`。
- 操作追溯：`audit_log` 记录 actor、role、action、target、detail、created_at；Agent 执行轨迹记录在 `agent_task.steps_json`。
