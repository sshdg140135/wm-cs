"""FastAPI 入口（api 进程）。"""

import logging

from fastapi import FastAPI

from app.logging_setup import setup_logging
from app.middleware import TraceIdMiddleware
from app.settings import get_settings

settings = get_settings()
setup_logging(settings.log_level)
log = logging.getLogger("app.main")

app = FastAPI(title=settings.app_name, version="0.1.0")
app.add_middleware(TraceIdMiddleware)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/readyz")
def readyz() -> dict[str, str]:
    # M1 起逐步加入 MySQL / Redis / ES 依赖检查
    return {"status": "ready"}


@app.on_event("startup")
def _startup() -> None:
    log.info("ai platform started env=%s", settings.env)
