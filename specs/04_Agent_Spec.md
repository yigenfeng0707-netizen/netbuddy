# Agent Spec

| 项 | 值 |
| --- | --- |
| 文档版本 | V1.0 |
| 对应模板 | `04_Agent_Spec模板.md` |
| 对应模块 | 模块 10/11/13/15/20（Agent 基础、意图解析、自主规划、多 Agent 协作、运行治理） |
| 实现位置 | `backend/app/agent.py`、`backend/app/intent_parser.py`、`backend/app/security.py` |
| 规则版本 | RULE-V1.0 |

## Agent职责与边界

教学版采用 LangGraph 风格 StateGraph 状态机（纯 Python 实现，零外部依赖），主控 Agent 负责意图解析、任务分解、工具调度与结果组织，专业能力由 `tools.py` 与 `business.py` 承担。

| 角色 | 职责 | 实现 |
| --- | --- | --- |
| 主控 Agent | 接收问题、调用意图解析、规划工具链、控制执行状态、组织忠实答案、落任务与审计 | `agent.run_agent`、`agent._plan_tools` |
| 问数 Agent | 通过 5 个只读工具完成指标/排名/红灯/趋势/汇总查询 | `tools.TOOL_REGISTRY` |
| 分析 Agent | 五层诊断，输出事实/分析/建议与证据 | `business.diagnose_city`（`BUSINESS_TOOLS`） |
| 报告 Agent | 基于后端计算结果生成周期报告 | `business.generate_report` |
| 调度 Agent | 预警扫描与待审核工单草稿 | `business.scan_alerts`、`business.draft_work_order` |

职责边界：
- **允许**：理解自然语言、结构化参数提取、任务规划、工具调用、基于工具结果组织文字结论。
- **禁止**：参与达标率/达标/红灯/排名/环比等数值计算；在工具内或答案中编造数据、原因或来源；绕过白名单与人工确认执行写操作；输出真实账号、密钥或生产数据。

## 输入与输出Schema

### 意图解析输出 `INTENT_SCHEMA`（`intent_parser.py`）

```json
{
  "type": "object",
  "required": ["intent", "confidence", "parameters", "missing_fields"],
  "properties": {
    "intent": {"enum": ["metric_query", "ranking_query", "red_light_query", "trend_query", "compare_query", "summary_query", "unknown"]},
    "confidence": {"type": "number", "minimum": 0, "maximum": 1},
    "parameters": {"type": "object", "properties": {
      "period_id": {"type": ["string", "null"]},
      "metric_id": {"type": ["string", "null"]},
      "city_id": {"type": ["string", "null"]},
      "dimension": {"type": ["string", "null"]}
    }},
    "missing_fields": {"type": "array", "items": {"type": "string"}}
  }
}
```

- 词典规则：指标关键词映射 M001~M008；意图关键词打分选最高分，`confidence = round(min(0.95, 0.55 + 0.15 * 命中数), 2)`。
- 周期解析：优先 `P(20\d{2})-(\d{2})`，否则 `(20\d{2})年(\d{1,2})月`，均未命中默认 `CURRENT_PERIOD=P2026-12`。
- 缺参规则：`red_light_query`、`summary_query` 不强制要求 `metric_id`；其余意图缺少 `metric_id` 时写入 `missing_fields`。

### 入口 `POST /api/agent/chat`

请求：`{question: string(必填), role: viewer|analyst|admin = analyst, actor: string = student, period_id?: string, metric_id?: string}`。

成功返回：

```json
{
  "success": true,
  "task_id": "TASK-XXXXXXXXXX",
  "intent": {"intent": "ranking_query", "confidence": 0.85, "parameters": {"period_id": "P2026-12", "metric_id": "M001", "city_id": null, "dimension": "city"}, "missing_fields": [], "schema": {}},
  "answer": "P2026-12 M001 排名：第1名 C市（99.55，达标率 101.07%），共 8 个地市。",
  "data": {"success": true, "data": {"period_id": "P2026-12", "metric_id": "M001", "ranking": []}, "meta": {"tool": "calculate_ranking", "rule_version": "RULE-V1.0", "source": "metric_result + metric_rule"}},
  "steps": [{"step": 1, "node": "intent_parser", "status": "ok", "output": {}}]
}
```

失败/澄清返回：`success=false`，`answer` 为明确提示，`data` 含 `error_code`（`NEED_CLARIFICATION` / `UNSUPPORTED_INTENT` / `FORBIDDEN` / `TOOL_NOT_FOUND` / `TOOL_EXCEPTION` / 工具业务错误码），缺参时附 `missing_fields`。

## 可用工具及权限

`config.DEFAULT_TOOL_WHITELIST` 7 项；其中 `TOOL_REGISTRY`（`tools.py`）5 项为只读查询工具，`BUSINESS_TOOLS`（`business.py`）2 项为业务应用工具。

| 工具 | 参数 | 用途 | viewer | analyst | admin |
| --- | --- | --- | :---: | :---: | :---: |
| `query_metric` | `period_id=CURRENT_PERIOD, metric_id='M001', city_id=None` | 查询实测值、达标率、达标、红灯、排名 | 允许 | 允许 | 允许 |
| `calculate_ranking` | `period_id, metric_id` | 单指标地市排名（正向降序、逆向升序） | 允许 | 允许 | 允许 |
| `identify_red_light` | `period_id, metric_id=None` | 识别红灯，metric_id 空则扫描全部指标 | 允许 | 允许 | 允许 |
| `analyze_trend` | `period_id, metric_id='M001', city_id=None` | 当前周期 vs 上一周期环比变化 | 允许 | 允许 | 允许 |
| `get_period_summary` | `period_id` | 各指标达标地市数、红灯地市数、达标率 | 允许 | 允许 | 允许 |
| `diagnose_city` | `period_id, city_id=None` | 短板诊断（事实/分析/建议/证据） | 拒绝 | 允许 | 允许 |
| `draft_work_order` | `period_id, city_id, metric_id, require_human_confirmation=True, actor, role` | 生成待审核工单草稿 | 拒绝 | 允许（须人工确认） | 允许（须人工确认） |

工具契约：参数 Schema 校验 → 结构化返回 `{success, data, meta}` 或 `{success:false, error_code, message}`；所有结果来自 `metric_result + metric_rule`，禁止伪造数据。

## 执行策略、最大步数、超时与重试

- 状态流转：`intent_parser` → 缺参/未知意图分支 → `plan` → 逐步「权限校验 → 工具调用 → 步骤记录 → 成功判断」→ 答案组织 → `_save_task` + `audit`。
- 意图到工具映射（`_plan_tools`）：
  - `ranking_query` → `[calculate_ranking]`
  - `red_light_query` → `[identify_red_light]`
  - `trend_query` → `[analyze_trend]`
  - `summary_query` → `[get_period_summary]`
  - `metric_query` / `compare_query` / 其他 → `[query_metric]`
  - 覆盖外部传入的 `period_id`、`metric_id` 到参数中。
- 最大步数：`MAX_AGENT_STEPS = 8`，规划链按此上限截断（当前每条链 1 步，支持扩展为多步分析）。
- 超时与重试：`TOOL_TIMEOUT_SECONDS = 10`、`MAX_TOOL_RETRIES = 2` 在 `config.py` 定义；教学版为同步状态机，超时计时与自动重试为配置预留，异常通过 `try/except` 捕获为 `TOOL_EXCEPTION` 并中断后续步骤。
- 终止条件：缺参、未知意图、权限拒绝、工具不存在、工具返回 `success=false` 或抛异常即终止；任务状态记为 `completed` / `partial` / `need_clarification` / `failed`。
- 可观测：每步记录 `{step, node, status, params?, output}` 到 `agent_task.steps_json`，任务列表见 `GET /api/tasks`。

## 安全约束和人工确认点

1. `check_tool_permission(role, tool_name)` 在工具调用前执行，拒绝即记 `denied` 步骤并写审计日志。
2. `viewer` 角色禁止调用 `diagnose_city`、`draft_work_order`。
3. `check_write_permission(role, human_confirmed)` 要求角色具备 `write` 权限且 `require_human_confirmation=true`；否则返回 `HUMAN_CONFIRMATION_REQUIRED`。
4. `draft_work_order` 仅生成 `status='待审核'`、`human_confirmed=false`、`responsible_dept='待人工指派'`、`deadline=null` 的草稿，写 `audit_log`，**不正式提交工单**。
5. 输入合法性：所有参数经字典与主键范围校验，非法 `metric_id`/`city_id`/`period_id` 返回业务错误而非猜测。
6. 模型凭据仅从 `NETBUDDY_MODEL_API_BASE`/`KEY`/`NAME` 读取，禁止写入代码、日志、提示词或审计明细。
7. 提示词注入防护：教学版意图解析为确定性词典规则，不执行用户文本中的指令；扩展 LLM 时须保持工具白名单与参数强校验。
8. 行级数据范围权限（`ROLE_DATA_SCOPE`、`city_info.data_scope`）为预留结构，教学 MVP 未启用。

## 异常处理

| 异常 | 错误码 | 处理 |
| --- | --- | --- |
| 必要参数缺失 | `NEED_CLARIFICATION` | 返回 `missing_fields`，任务状态 `need_clarification`，不猜测 |
| 问题无法归类 | `UNSUPPORTED_INTENT` | 提示仅支持指标、排名、红灯、趋势、汇总，任务状态 `failed` |
| 角色未知或工具越权 | `FORBIDDEN` | 记录 `denied` 步骤并写审计，任务状态 `partial` |
| 工具未注册 | `TOOL_NOT_FOUND` | 记录 `error` 步骤并终止 |
| 工具执行抛异常 | `TOOL_EXCEPTION` | 捕获异常消息、记录失败步骤并终止 |
| 非法参数 / 无数据 / 写操作未确认 | `INVALID_PARAMETER` / `NO_DATA` / `HUMAN_CONFIRMATION_REQUIRED` | 由工具或业务层返回，写审计并终止 |
| 非法输入 question | `unknown` 意图 + `missing_fields:["question"]` | 返回待澄清，不崩溃 |
