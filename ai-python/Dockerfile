# ai-python 镜像（M4-T4.4）：uv 锁文件安装（api 与 worker 共用一个镜像，命令不同）
FROM ghcr.io/astral-sh/uv:0.5-python3.12-bookworm-slim

WORKDIR /app
# 先依赖后源码，利用层缓存
COPY ai-python/pyproject.toml ai-python/uv.lock ./
RUN uv sync --locked --no-install-project --no-dev
COPY ai-python/ ./
RUN uv sync --locked --no-dev

RUN useradd -r -u 10001 appuser && chown -R appuser /app
USER appuser
EXPOSE 8000
ENV PATH="/app/.venv/bin:$PATH"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
