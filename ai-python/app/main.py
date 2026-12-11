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


def _build_graph_deps() -> object:
    """装配对话图依赖（T2.7）：节点内部对依赖缺失/故障逐级降级，装配失败仅告警。"""
    from types import SimpleNamespace

    from sqlalchemy import create_engine

    from app.cache import RedisCache
    from app.embedding.factory import build_embedding
    from app.java_client import JavaRuntimeConfigClient, JavaToolClient
    from app.llm.gateway import LlmGateway, Tier
    from app.llm.log_writer import LlmCallLogWriter
    from app.llm.observer import LogWritingObserver
    from app.llm.providers.openai import OpenAiProvider
    from app.retrieval.es_client import EsClient
    from app.retrieval.faq import FaqMatcher
    from app.retrieval.hybrid import HybridRetriever
    from app.retrieval.rerank import AliyunReranker
    from app.runtime_config import RuntimeConfigCache
    from app.translate.service import TranslationService

    # llm_call_log（T2.2）：Python 直写 MySQL；引擎懒连接，DB 故障由 writer 吞掉
    engine = create_engine(settings.mysql_dsn, pool_pre_ping=True)
    log_writer = LlmCallLogWriter(conn_factory=engine.begin)

    # 无 key 环境（本地联调）：gateway=None，节点按「模型不可用」降级（规则快路 + 工具结果直述）
    gateway = None
    if settings.openai_api_key:
        gateway = LlmGateway(
            provider=OpenAiProvider(
                api_key=settings.openai_api_key, base_url=settings.openai_base_url
            ),
            models={
                Tier.SMALL: settings.openai_model_small,
                Tier.MEDIUM: settings.openai_model_medium,
                Tier.LARGE: settings.openai_model_large,
                Tier.FALLBACK: settings.openai_model_fallback,
            },
            observer=LogWritingObserver(writer=log_writer),
        )
    else:
        log.warning("OPENAI_API_KEY 未配置：LLM 网关关闭，节点走规则/模板降级")

    embedding = build_embedding(settings)
    es = EsClient(settings.es_url)
    runtime_config_client = JavaRuntimeConfigClient(
        base_url=settings.java_base_url, internal_token=settings.internal_token
    )
    translator = (
        TranslationService(gateway=gateway, cache=RedisCache(settings.redis_url))
        if gateway is not None
        else None
    )

    return SimpleNamespace(
        gateway=gateway,
        retriever=HybridRetriever(es=es, embedding=embedding),
        faq_matcher=FaqMatcher(es=es, embedding=embedding),
        reranker=AliyunReranker(
            api_key=settings.dashscope_api_key, base_url=settings.dashscope_base_url
        ),
        translator=translator,
        tool_client=JavaToolClient(
            base_url=settings.java_base_url, internal_token=settings.internal_token
        ),
        runtime_config_cache=RuntimeConfigCache(client=runtime_config_client),
    )


@asynccontextmanager
async def lifespan(_: FastAPI) -> Iterator[None]:
    from app.routers import rag, respond

    try:
        rag._deps = _build_ingest_pipeline()
        log.info("ingest pipeline ready")
    except Exception as exc:
        rag._deps = None
        log.warning("ingest pipeline unavailable: %s", exc)
    try:
        respond._deps = _build_graph_deps()
        log.info("graph deps ready")
    except Exception as exc:
        respond._deps = None
        log.warning("graph deps unavailable: %s", exc)
    try:
        # 检索接口复用图依赖里的 retriever / faq_matcher（T2.4 / T2.6）
        rag._retrieval_deps = respond._deps
    except Exception as exc:
        rag._retrieval_deps = None
        log.warning("retrieval deps unavailable: %s", exc)
    log.info("ai platform started env=%s", settings.env)
    yield


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
app.add_middleware(TraceIdMiddleware)

from app.routers import rag, respond  # noqa: E402 - 路由依赖 settings 初始化

app.include_router(rag.router)
app.include_router(respond.router)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/readyz")
def readyz() -> dict[str, str]:
    # M1 起逐步加入 MySQL / Redis / ES 依赖检查
    return {"status": "ready"}
