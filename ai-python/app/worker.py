"""摄取 worker 入口（worker 进程）：全量重建索引的 CLI 兜底（design.md §7.2 第 6 点）。

常规增量摄取走 Java worker → POST /internal/rag/ingest；本脚本用于：
- ES 索引重建后的全量回灌；
- 生产事故后的兜底修复。

用法：uv run python -m app.worker [--articles-only|--faq-only]
"""

from __future__ import annotations

import argparse
import logging

from app.embedding.factory import build_embedding
from app.ingest.pipeline import IngestPipeline
from app.ingest.repository import KnowledgeRepository
from app.logging_setup import setup_logging
from app.retrieval.es_client import EsClient
from app.settings import get_settings

log = logging.getLogger("app.worker")


def build_pipeline() -> IngestPipeline:
    s = get_settings()
    return IngestPipeline(
        repo=KnowledgeRepository(s.mysql_dsn),
        embedding=build_embedding(s),
        es=EsClient(s.es_url),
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

    pipeline = build_pipeline()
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
