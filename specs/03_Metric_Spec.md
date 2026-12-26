# Metric Spec

| 项 | 值 |
| --- | --- |
| 文档版本 | V1.0 |
| 对应模板 | `03_Metric_Spec模板.md` |
| 对应模块 | 模块 9（指标计算引擎与业务规则开发） |
| 实现位置 | `backend/app/metric_engine.py`、`backend/app/tools.py` |
| 规则版本 | RULE-V1.0 |
| 口径来源 | `data/standard/02_模拟数据包_学员版.xlsx`「指标字典」「指标规则」；验收基准 `03_讲师参考计算与验收_仅验收基准.xlsx` |

核心原则：达标率、达标判定、红灯判定、排名与环比**必须由确定性程序完成**，大模型不参与、不可覆盖。

## 指标编码、名称、单位、方向

| 编码 | 名称 | 单位 | 方向 | ranking_rule | rank_order |
| --- | --- | --- | --- | --- | --- |
| M001 | 网络覆盖率 | % | 正向 | 越高越好 | DESC |
| M002 | 5G驻留比 | % | 正向 | 越高越好 | DESC |
| M003 | 用户感知速率 | Mbps | 正向 | 越高越好 | DESC |
| M004 | 网络掉线率 | % | 逆向 | 越低越好 | ASC |
| M005 | 网络拥塞率 | % | 逆向 | 越低越好 | ASC |
| M006 | 故障平均修复时长 | 分钟 | 逆向 | 越低越好 | ASC |
| M007 | 投诉率 | 次/万户 | 逆向 | 越低越好 | ASC |
| M008 | 业务可用率 | % | 正向 | 越高越好 | DESC |

## 基准值、挑战值、红灯阈值

| 编码 | 名称 | baseline_value | challenge_value | red_threshold | red_operator | 达标表达式 |
| --- | --- | --- | --- | --- | --- | --- |
| M001 | 网络覆盖率 | 97.5 | 98.5 | 96.5 | `<` | `actual >= 98.5` |
| M002 | 5G驻留比 | 80 | 85 | 75 | `<` | `actual >= 85` |
| M003 | 用户感知速率 | 220 | 250 | 180 | `<` | `actual >= 250` |
| M004 | 网络掉线率 | 0.45 | 0.35 | 0.6 | `>` | `actual <= 0.35` |
| M005 | 网络拥塞率 | 3 | 2 | 4 | `>` | `actual <= 2` |
| M006 | 故障平均修复时长 | 60 | 45 | 75 | `>` | `actual <= 45` |
| M007 | 投诉率 | 1.8 | 1.2 | 2.5 | `>` | `actual <= 1.2` |
| M008 | 业务可用率 | 99.9 | 99.95 | 99.8 | `<` | `actual >= 99.95` |

上述参数持久化于 `metric_definition` 与 `metric_rule(rule_version='RULE-V1.0')`，计算引擎从规则表读取，不硬编码在函数内。

## 达标公式、红灯判定、排名方向

依据 `metric_engine.py`：

| 方向 | 达标率公式 | 达标判定 | 红灯判定 | 排名方向 | 实现函数 |
| --- | --- | --- | --- | --- | --- |
| 正向 | `actual / challenge × 100%` | `actual >= challenge` | `actual < red_threshold` | 按 `actual_value` 降序（1 为最优） | `calculate_metric`、`rank_values` |
| 逆向 | `challenge / actual × 100%`；`actual == 0` 时按 `100.0%` | `actual <= challenge` | `actual > red_threshold` | 按 `actual_value` 升序（1 为最优） | `calculate_metric`、`rank_values` |

- 达标率四舍五入保留 2 位小数（`round(attainment, 2)`）；结果以百分比数值返回（如 `101.07` 表示 101.07%）。
- 排名在同一 `(period_id, metric_id)` 内对 8 个地市计算，返回 `rank=1..8`，同值按稳定排序先后赋名次。
- `compute_period_metric(rows, direction, challenge, red_threshold)` 一次性对同周期同指标的地市结果计算达标率、达标、红灯与排名。
- 环比 `period_over_period(actual, previous)`：`delta = round(actual - previous, 4)`，`delta_pct = round(delta / abs(previous) * 100, 2)`；`previous is None or previous == 0` 时返回 `{delta: None, delta_pct: None, available: False}`。上一周期由 `competition_period.sequence` 排序定位（P2026-12 → P2026-11）。
- 周期汇总 `get_period_summary`：`met_city_count` 为满足 `is_met` 的地市数，`red_city_count` 为满足 `is_red` 的地市数，`met_rate_pct = round(met / city_count * 100, 2)`（无数据时 0.0）。

## 规则版本和生效周期

- 规则版本：`RULE-V1.0`，`effective_period=P2026-09`，适用于 P2026-09、P2026-10、P2026-11、P2026-12 四个周期。
- 覆盖范围：1 个竞赛（COMP-NET-2026）× 4 周期 × 8 地市 × 8 指标 = 256 条核心指标结果。
- 当前周期 `CURRENT_PERIOD=P2026-12`，上一周期 P2026-11；工具默认参数使用当前周期。
- 所有工具返回 `meta.rule_version=RULE-V1.0` 与 `meta.source="metric_result + metric_rule"`，讲师参考基准亦标注 `rule_version` 便于核对。
- 规则变更须新增 `metric_rule` 版本记录，不覆盖 `RULE-V1.0` 历史行。

## 边界与异常测试

| 编号 | 场景 | 输入 | 预期结果 |
| --- | --- | --- | --- |
| BT-01 | 正向恰好达标 | M001 actual=98.5, challenge=98.5, red=96.5 | 达标率 100.0，`is_met=true`，`is_red=false` |
| BT-02 | 正向恰好红灯 | M001 actual=96.5 | `is_red=false`（红灯为严格小于） |
| BT-03 | 正向低于红灯 | M002 actual=74.34（P2026-12 D市） | `is_red=true`，`is_met=false`，达标率 87.46 |
| BT-04 | 逆向恰好达标 | M004 actual=0.35, challenge=0.35, red=0.6 | 达标率 100.0，`is_met=true`，`is_red=false` |
| BT-05 | 逆向恰好红灯 | M004 actual=0.6 | `is_red=false`（红灯为严格大于） |
| BT-06 | 逆向超过红灯 | M004 actual=0.656（P2026-12 D市） | `is_red=true`，达标率 53.35 |
| BT-07 | 逆向零值特殊处理 | M004 actual=0, challenge=0.35 | 达标率 100.0，`is_met=true`，`is_red=false`，无除零异常 |
| BT-08 | 正向零挑战值防御 | challenge=0 | 达标率 0.0，不抛除零异常 |
| BT-09 | 空值校验 | actual / challenge / red_threshold 任一为 None | 抛 `ValueError("actual、challenge和red_threshold不能为空")` |
| BT-10 | 非法方向 | direction="中性" | 抛 `ValueError("direction仅支持正向或逆向")` |
| BT-11 | 排名方向 | M001（正向）8 地市 | 按 actual 降序；P2026-12 第 1 名 C市 99.55（101.07%），第 8 名 D市 96.62 |
| BT-12 | 排名方向 | M004（逆向）8 地市 | 按 actual 升序；P2026-12 第 1 名 C市 0.272 |
| BT-13 | 环比上期缺失 | previous=None | `available=false`、`delta=null`、`delta_pct=null` |
| BT-14 | 环比上期为 0 | previous=0 | `available=false`、`delta=null`、`delta_pct=null` |
| BT-15 | 本期汇总基准 | P2026-12 全指标 | 8 项指标，达标地市合计 21，红灯合计 2；红灯明细 D市 M002(74.34)、D市 M004(0.656) |
