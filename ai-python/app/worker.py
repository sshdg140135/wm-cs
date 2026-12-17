"""摄取 worker 入口（worker 进程）：全量重建索引的 CLI 兜底（design.md §7.2 第 6 点）。

常规增量摄取走 Java worker → POST /internal/rag/ingest；本脚本用于：
- ES 索引重建后的全量回灌；
- 生产事故后的兜底修复。

AI 依赖配置（embedding 模型/密钥、切分参数）优先从 Java 内部接口读取（T3.11 后台化），
Java 不可达时回落 env（与 api 进程的 AiConfigCache 语义一致）。

用法：uv run python -m app.worker [--articles-only|--faq-only]
"""

from __future__ import annotations

import argparse
import asyncio
import logging

from app.ai_config import AiRuntimeConfig, merge_config
from app.embedding.factory import build_embedding_from
from app.ingest.pipeline import IngestPipeline
from app.ingest.repository import KnowledgeRepository
from app.logging_setup import setup_logging
from app.retrieval.es_client import EsClient
from app.settings import Settings, get_settings

log = logging.getLogger("app.worker")


async def _load_runtime_config(s: Settings) -> AiRuntimeConfig:
    """后台配置（Java）优先，失败回落 env（容器/Jobs 里 Java 尚未就绪也不阻塞重建）。"""
    from app.java_client import JavaAiConfigClient

    client = JavaAiConfigClient(base_url=s.java_base_url, internal_token=s.internal_token)
    try:
        raw = await client.fetch()
        log.info("runtime config loaded from java (fingerprint=%s)", raw.get("fingerprint"))
        return merge_config(raw, s)
    except Exception as e:
        log.warning("java ai config unavailable, using env: %s", e)
        return merge_config({}, s)


def build_pipeline(s: Settings, cfg: AiRuntimeConfig) -> IngestPipeline:
    return IngestPipeline(
        repo=KnowledgeRepository(s.mysql_dsn),
        embedding=build_embedding_from(cfg),
        es=EsClient(s.es_url),
        chunk_max_tokens=cfg.chunk_max_tokens,
        chunk_overlap_tokens=cfg.chunk_overlap_tokens,
    )


def rebuild_articles(pipeline: IngestPipeline, repo: KnowledgeRepository) -> None:
    versions = repo.list_published_article_versions()
    log.info("rebuilding %d article versions", len(versions))
    for v in versions:
        result = pipeline.ingest_article(v["article_id"], v["version_id"])
        log.info("article %s v%s -> %s", v["article_id"], v["version_id"], result)


def rebuild_faq(pipeline: IngestPipeline, repo: KnowledgeRepository) -> None:
    faq_ids = repo.list_published_faq_ids()
    log.info("rebuilding %d faqs", len(faq_ids))
    for faq_id in faq_ids:
        result = pipeline.ingest_faq(faq_id)
        log.info("faq %s -> %s", faq_id, result)


def main() -> None:
    s = get_settings()
    setup_logging(s.log_level)
    parser = argparse.ArgumentParser(description="wm-cs ingest worker: full index rebuild")
    parser.add_argument("--articles-only", action="store_true")
    parser.add_argument("--faq-only", action="store_true")
    args = parser.parse_args()

    cfg = asyncio.run(_load_runtime_config(s))
    log.info(
        "rebuild with provider=%s model=%s chunk=%d/%d",
        cfg.embedding_provider,
        cfg.embedding_model,
        cfg.chunk_max_tokens,
        cfg.chunk_overlap_tokens,
    )
    pipeline = build_pipeline(s, cfg)
    repo = KnowledgeRepository(s.mysql_dsn)
    try:
        if not args.faq_only:
            rebuild_articles(pipeline, repo)
        if not args.articles_only:
            rebuild_faq(pipeline, repo)
    finally:
        repo.close()
    log.info("rebuild done")


if __name__ == "__main__":
    main()
