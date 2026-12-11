"""FastAPI 入口（api 进程）。"""

import logging
from collections.abc import Iterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.logging_setup import setup_logging
from app.middleware import TraceIdMiddleware
from app.settings import get_settings

settings = get_settings()
setup_logging(settings.log_level)
log = logging.getLogger("app.main")


def _build_ingest_pipeline() -> object:
    """惰性装配摄取依赖：MySQL/ES/embedding 任一不可用不影响 api 进程其他路由（降级）。"""
    from app.embedding.factory import build_embedding
    from app.ingest.pipeline import IngestPipeline
    from app.ingest.repository import KnowledgeRepository
    from app.retrieval.es_client import EsClient

    return IngestPipeline(
        repo=KnowledgeRepository(settings.mysql_dsn),
        embedding=build_embedding(settings),
        es=EsClient(settings.es_url),
    )


@asynccontextmanager
async def lifespan(_: FastAPI) -> Iterator[None]:
    from app.routers import rag

    try:
        rag._deps = _build_ingest_pipeline()
        log.info("ingest pipeline ready")
    except Exception as exc:
        rag._deps = None
        log.warning("ingest pipeline unavailable: %s", exc)
    log.info("ai platform started env=%s", settings.env)
    yield


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
app.add_middleware(TraceIdMiddleware)

from app.routers import rag  # noqa: E402 - 路由依赖 settings 初始化

app.include_router(rag.router)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/readyz")
def readyz() -> dict[str, str]:
    # M1 起逐步加入 MySQL / Redis / ES 依赖检查
    return {"status": "ready"}
