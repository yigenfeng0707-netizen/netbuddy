# NetBuddy 前端驾驶舱

PC 端网络运营智能体教学原型单页应用，原生 HTML + CSS + JavaScript 实现，无构建工具、无外部 CDN 依赖，可离线展示并与后端 API 联调。

## 文件

- `index.html`：完整单页应用（驾驶舱、排名、红灯、汇总、趋势、报告、智能问数、工单与人工确认草稿）。

## 启动方式

### 方式一：FastAPI 同源托管（推荐）

后端在 `backend/app/main.py` 中挂载静态目录：

```python
from fastapi.staticfiles import StaticFiles
app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")
```

启动后端后访问 `http://127.0.0.1:8000/`。前端自动使用同源地址请求 `/api/...`，无跨域问题。

### 方式二：浏览器直接打开

双击 `frontend/index.html`，默认请求 `http://127.0.0.1:8000`。若后端未开启 CORS，建议在后端添加 `CORSMiddleware` 允许本地文件来源，或改用方式一 / 方式三。

也可通过 URL 参数指定后端地址：

```
file:///.../frontend/index.html?api=http://127.0.0.1:8000
```

页面右上角「服务设置」可持久化自定义 API 基础地址（保存在浏览器 localStorage）。

### 方式三：Docker Compose 的 Nginx 静态托管（可选）

在项目根目录执行：

```bash
cp config/.env.example config/.env
docker compose -f deploy/docker-compose.yml --profile frontend up -d --build
```

前端访问 `http://127.0.0.1:8080/`，Nginx 将 `/api/` 与 `/health` 反向代理到后端 `netbuddy-backend:8000`，同样无跨域问题。

## 首次使用

1. 启动后端（`uvicorn backend.app.main:app --reload --port 8000`）。
2. 点击页面右上角「初始化数据」，调用 `POST /api/data/seed` 写入元数据与 256 条标准教学数据。
3. 选择考评周期（默认 `P2026-12`）与考评指标（默认 `M001`），页面自动刷新。

## 对接的后端接口

| 功能 | 接口 |
| --- | --- |
| 健康检查 | `GET /health` |
| 数据初始化 | `POST /api/data/seed` |
| 地市排名表与柱状图 | `POST /api/metrics/ranking` |
| 红灯指标列表与建单入口 | `GET /api/metrics/red-light?period_id=` |
| 指标达标汇总与 KPI | `GET /api/metrics/summary?period_id=` |
| 周期趋势（并行查询 4 个周期汇总） | `GET /api/metrics/summary?period_id=` |
| 考评报告生成与 Markdown 预览 | `POST /api/report/generate` |
| 智能问数（结论 / 意图 / 执行步骤 / 结构化数据） | `POST /api/agent/chat` |
| 整改工单列表 | `GET /api/work-orders` |
| 工单草稿（`require_human_confirmation=true`） | `POST /api/work-orders/draft` |

## 界面状态

每个数据区域均包含加载中、无数据、请求失败与重试状态；后端不可达时顶部显示横幅提示并提供「服务设置」入口。所有动态文本均做 HTML 转义，避免注入风险。

## 说明

全部指标、地市、工单数据均为虚构教学数据，页面不保存任何账号或密钥。
