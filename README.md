# NetBuddy 网络运营智能体（教学 MVP）

> 「AI Coding 赋能智能体开发实战」四天培训贯穿项目 · **全部为虚构教学模拟数据，不对应真实生产系统**

围绕网络质量指标竞赛考评，打通 **智能问数 → 规则计算 → AI 分析 → 预警推送 → 报告生成 → 工单预填 → 整改跟踪** 的核心业务链路，交付一个可运行、可演示、可测试、可部署的 NetBuddy MVP 原型。

## 一、快速启动

```bash
# 方式一：本地 Python（需 Python 3.10+，已安装 requirements.txt 依赖）
pip install -r requirements.txt
cd backend
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# 方式二：Docker Compose
cd deploy
docker compose up --build -d
```

启动后访问：
- 驾驶舱前端：<http://127.0.0.1:8000/>
- 接口文档：<http://127.0.0.1:8000/docs>
- 健康检查：<http://127.0.0.1:8000/health>

首次启动会自动初始化 SQLite 数据库并导入 256 条标准指标结果；也可手动调用 `POST /api/data/seed`。

## 二、运行测试

```bash
cd backend
pytest -q
```

其中 `test_all_256_rows_match_instructor_reference` 会将程序计算的达标率、达标、红灯、排名与讲师参考结果 **256 条逐条比对**，确保规则引擎确定性正确。

## 三、目录结构

```
NetBuddy/
├── docs/          # PRD、架构说明、用户指南、验收报告、24模块提示词
├── specs/         # Business/Data/Metric/Agent/API/UI/Test 七类规格
├── backend/       # FastAPI 应用与 pytest 单元测试、接口测试、端到端测试
│   └── app/
│       ├── config.py / db.py / data_ingest.py / metric_engine.py
│       ├── intent_parser.py / tools.py / agent.py / security.py
│       ├── business.py / main.py
├── frontend/      # 零构建依赖的 PC 端网络运营驾驶舱（原生 HTML/CSS/JS）
├── agent/ tools/  # Agent 与 Tools 开发说明目录
├── data/          # raw 原始数据文件 / standard 标准化数据包
├── config/        # .env.example 环境变量示例
├── deploy/        # Dockerfile / docker-compose.yml
└── requirements.txt
```

## 四、核心能力

| 能力 | 实现位置 | 说明 |
| --- | --- | --- |
| 多源数据接入与清洗 | `app/data_ingest.py` | 字段集 A/B 映射、类型转换、异常识别与隔离、导入批次追溯 |
| 四级调度模型 | `app/db.py` | 竞赛-周期-指标-地市，含规则版本与批次追溯 |
| 确定性指标引擎 | `app/metric_engine.py` | 正向/逆向达标率、达标、红灯、排名、环比；与大模型解耦 |
| 意图解析 | `app/intent_parser.py` | 6 类意图 + JSON Schema，缺参返回待确认字段，不猜测 |
| Tools / API | `app/tools.py` | 排名、红灯、趋势、指标查询、周期汇总，结果可追溯 |
| Agent 编排 | `app/agent.py` | 状态机、自主规划、工具白名单、最大步数、执行步骤记录 |
| 诊断 / 预警 / 报告 / 工单 | `app/business.py` | 五层诊断、预警去重、Markdown 报告、人工确认工单草稿 |
| 安全与治理 | `app/security.py` | RBAC、工具权限、写操作人工确认、审计日志 |

## 五、教学口径与边界

- **数据规模**：1 竞赛 × 4 周期（P2026-09~12，当前 P2026-12）× 8 地市 × 8 指标 = 256 条核心结果。
- **指标方向**：正向 M001/M002/M003/M008（实际≥挑战达标，降序排名）；逆向 M004/M005/M006/M007（实际≤挑战达标，升序排名）。
- **职责边界**：大模型负责语言理解、任务组织与文字生成；排名、达标率、红灯等关键计算**必须由确定性程序完成**。
- **人工把关**：工单提交、写操作必须经人工确认；AI 生成内容为待审核建议。
- **非生产系统**：审批、SSO、消息推送、内部业务系统连接均为模拟或预留接口；真实公式、阈值、权重须以客户正式业务口径为准。模型服务地址与密钥仅从环境变量读取，代码库不含任何真实凭据。
