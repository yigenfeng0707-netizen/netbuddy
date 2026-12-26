# NetBuddy 魔搭创空间（ModelScope Studio）Docker 部署镜像
# 魔搭 Docker 类型要求：仓库根目录 Dockerfile，服务监听 0.0.0.0:7860，禁用 8080
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app:/app/backend \
    NETBUDDY_DB_PATH=/mnt/workspace/netbuddy.db \
    NETBUDDY_REPORT_DIR=/mnt/workspace/reports

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY backend/ /app/backend/
COPY data/ /app/data/
COPY frontend/ /app/frontend/
COPY config/ /app/config/

# 魔搭持久化目录，重启不丢失数据库与报告
RUN mkdir -p /mnt/workspace/reports

EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:7860/health', timeout=3)" || exit 1

CMD ["uvicorn", "backend.app.main:app", "--app-dir", "/app", "--host", "0.0.0.0", "--port", "7860"]
