# NetBuddy 后端容器镜像（FastAPI + uvicorn）
# 构建上下文为项目根目录：
#   docker build -f deploy/Dockerfile -t netbuddy-backend:latest .
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app:/app/backend \
    NETBUDDY_DB_PATH=/app/storage/netbuddy.db \
    NETBUDDY_REPORT_DIR=/app/storage/reports

WORKDIR /app

# 先复制后端代码，若存在 requirements.txt 则按其安装依赖
COPY backend/ /app/backend/
COPY requirements.txt /app/requirements.txt
RUN if [ -f /app/requirements.txt ]; then \
        pip install --no-cache-dir -r /app/requirements.txt; \
    elif [ -f /app/backend/requirements.txt ]; then \
        pip install --no-cache-dir -r /app/backend/requirements.txt; \
    fi \
    && pip install --no-cache-dir "fastapi>=0.110" "uvicorn[standard]>=0.27" "pandas>=2.0" "openpyxl>=3.1"

# 标准数据包与前端静态资源一并打包进镜像（只读参考数据）
COPY data/ /app/data/
COPY frontend/ /app/frontend/
COPY config/ /app/config/

RUN mkdir -p /app/storage/reports

EXPOSE 8000

# 通过 Python 标准库探测 /health，避免依赖 curl
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)" || exit 1

# 兼容 backend/app/main.py、backend/main.py 或 app/main.py 三种入口布局
CMD ["sh", "-c", "\
    if [ -f /app/backend/app/main.py ]; then \
        MODULE='backend.app.main:app'; APP_DIR='/app'; \
    elif [ -f /app/backend/main.py ]; then \
        MODULE='backend.main:app'; APP_DIR='/app'; \
    else \
        MODULE='main:app'; APP_DIR='/app/backend'; \
    fi; \
    echo \"Starting NetBuddy backend: ${MODULE} (app-dir=${APP_DIR})\"; \
    exec uvicorn \"${MODULE}\" --app-dir \"${APP_DIR}\" --host 0.0.0.0 --port 8000 \
"]
