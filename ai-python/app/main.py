"""FastAPI 入口（api 进程）。M0-T0.7 补齐 settings / 结构化日志 / 业务路由。"""

from fastapi import FastAPI

app = FastAPI(title="wm-cs AI Platform", version="0.1.0")


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}
