"""FastAPI 入口（api 进程）。"""

import logging
from collections.abc import Iterator
from contextlib import asynccontextmanager
from types import SimpleNamespace
from typing import Any

from fastapi import FastAPI

from app.logging_setup import setup_logging
from app.middleware import TraceIdMiddleware
from app.settings import get_settings

settings = get_settings()
setup_logging(settings.log_level)
log = logging.getLogger("app.main")


def _build_ingest_pipeline(cfg: Any, *, embedding: Any = None) -> object:
    """惰性装配摄取依赖：MySQL/ES/embedding 任一不可用不影响 api 进程其他路由（降级）。"""
    from app.embedding.factory import build_embedding_from
    from app.ingest.pipeline import IngestPipeline
    from app.ingest.repository import KnowledgeRepository
    from app.retrieval.es_client import EsClient

    return IngestPipeline(
        repo=KnowledgeRepository(settings.mysql_dsn),
        embedding=embedding if embedding is not None else build_embedding_from(cfg),
        es=EsClient(settings.es_url),
        chunk_max_tokens=cfg.chunk_max_tokens,
        chunk_overlap_tokens=cfg.chunk_overlap_tokens,
    )


def _build_ai_deps(cfg: Any) -> object:
    """按合并后的运行时配置装配对话图依赖（M3-T3.11：可在后台改、热重建）。"""
    from app.cache import RedisCache
    from app.embedding.factory import build_embedding_from
    from app.java_client import JavaRuntimeConfigClient, JavaToolClient
    from app.llm.gateway import LlmGateway, Tier
    from app.llm.observer import LogWritingObserver
    from app.llm.providers.openai import OpenAiProvider
    from app.retrieval.es_client import EsClient
    from app.retrieval.faq import FaqMatcher
    from app.retrieval.hybrid import HybridRetriever
    from app.retrieval.rerank import AliyunReranker
    from app.runtime_config import RuntimeConfigCache
    from app.translate.service import TranslationService

    # llm_call_log（T2.2）：Python 直写 MySQL；引擎懒连接，DB 故障由 writer 吞掉
    log_writer = _llm_log_writer(cfg)

    # 无 key（后台与 env 均未配）：gateway=None，节点按「模型不可用」降级
    gateway = None
    if cfg.gateway_enabled:
        gateway = LlmGateway(
            provider=OpenAiProvider(
                api_key=cfg.llm_api_key,
                base_url=cfg.llm_base_url,
                timeout=cfg.llm_timeout,
            ),
            models={
                Tier.SMALL: cfg.llm_models["small"],
                Tier.MEDIUM: cfg.llm_models["medium"],
                Tier.LARGE: cfg.llm_models["large"],
                Tier.FALLBACK: cfg.llm_models["fallback"],
            },
            observer=LogWritingObserver(writer=log_writer),
        )
    else:
        log.warning("LLM apiKey 未配置（后台 ai_llm / 环境 OPENAI_API_KEY）：节点走规则/模板降级")

    embedding = build_embedding_from(cfg)
    # T4.3：查询向量缓存（进程内 LRU + Redis；摄取批量路径不受影响）
    from app.embedding.cache import CachingEmbedding

    embedding = CachingEmbedding(embedding, cache=RedisCache(settings.redis_url))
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
        retriever=HybridRetriever(es=es, embedding=embedding, top_k_each=cfg.top_k_each),
        faq_matcher=FaqMatcher(
            es=es,
            embedding=embedding,
            direct_threshold=cfg.faq_direct_threshold,
            suggest_threshold=cfg.faq_suggest_threshold,
            max_suggestions=cfg.max_suggestions,
        ),
        reranker=(
            AliyunReranker(
                api_key=cfg.rerank_api_key,
                base_url=cfg.rerank_base_url,
                model=cfg.rerank_model,
                timeout=cfg.rerank_timeout,
            )
            if cfg.rerank_enabled
            else None
        ),
        translator=translator,
        tool_client=JavaToolClient(
            base_url=settings.java_base_url, internal_token=settings.internal_token
        ),
        runtime_config_cache=RuntimeConfigCache(client=runtime_config_client),
        ai_config=cfg,
        embedding=embedding,
    )


class DepsManager:
    """依赖容器 + 配置指纹热重建（M3-T3.11）：后台改动 30s 内生效，无需重启。"""

    def __init__(self) -> None:
        self._cache: Any = None
        self._deps: Any = None
        self._ingest: Any = None
        self._fingerprint: str | None = None

    @property
    def deps(self) -> Any:
        return self._deps

    @property
    def ingest(self) -> Any:
        return self._ingest

    async def ensure_fresh(self) -> Any:
        """读取（带 TTL 的）AI 配置；指纹变化时重建依赖并原子替换。"""
        try:
            cfg = await self._cache.get()
        except Exception as exc:
            log.warning("ai config unavailable: %s", exc)
            return self._deps
        if cfg.fingerprint == self._fingerprint and self._deps is not None:
            return self._deps
        if self._fingerprint is not None:
            log.info(
                "ai config changed (fingerprint %s→%s), rebuilding deps",
                self._fingerprint,
                cfg.fingerprint,
            )
        self._rebuild(cfg)
        self._fingerprint = cfg.fingerprint
        return self._deps

    def _rebuild(self, cfg: Any) -> None:
        try:
            deps = _build_ai_deps(cfg)
            self._deps = deps
            log.info("graph deps rebuilt")
        except Exception as exc:
            log.warning("graph deps rebuild failed: %s", exc)
            return
        try:
            self._ingest = _build_ingest_pipeline(cfg, embedding=deps.embedding)
            log.info("ingest pipeline rebuilt")
        except Exception as exc:
            log.warning("ingest pipeline unavailable: %s", exc)

    async def bootstrap(self) -> None:
        from app.ai_config import AiConfigCache
        from app.java_client import JavaAiConfigClient

        self._cache = AiConfigCache(
            client=JavaAiConfigClient(
                base_url=settings.java_base_url, internal_token=settings.internal_token
            ),
            settings=settings,
        )
        await self.ensure_fresh()


_deps_manager = DepsManager()

# 引擎复用于所有重建（create_engine 不建连接，连接池按需建立）
_llm_log_engine: Any = None


def _llm_log_writer(cfg: Any) -> Any:
    global _llm_log_engine
    from sqlalchemy import create_engine

    from app.llm.log_writer import LlmCallLogWriter

    if _llm_log_engine is None:
        _llm_log_engine = create_engine(settings.mysql_dsn, pool_pre_ping=True)
    return LlmCallLogWriter(conn_factory=_llm_log_engine.begin)


@asynccontextmanager
async def lifespan(_: FastAPI) -> Iterator[None]:
    from app.routers import rag, respond

    respond._deps_provider = _deps_manager
    rag._deps_provider = _deps_manager
    await _deps_manager.bootstrap()
    log.info(
        "ai platform started env=%s gateway=%s",
        settings.env,
        "on" if getattr(_deps_manager.deps, "gateway", None) is not None else "off(rule-fallback)",
    )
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
