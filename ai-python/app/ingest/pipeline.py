"""摄取管道（M1-T1.9）：读取源内容 → 解析 → 切分 → 向量化 → 写 ES（双索引）→ 删旧版本。

幂等：chunk_id 取 (article_version_id, seq) 的确定性哈希前缀，重复摄取覆盖写同一批文档；
每次摄取前先按 article_version_id / faq_id 删除旧文档，保证删改后不残留。
"""

from __future__ import annotations

import hashlib
import logging
from typing import Any

from app.embedding.aliyun_embedding import AliyunEmbeddingClient
from app.ingest.chunker import split_sections
from app.ingest.parsers import parse_markdown
from app.ingest.repository import KnowledgeRepository
from app.retrieval.es_client import FAQ_ALIAS, KB_ALIAS

log = logging.getLogger("app.ingest.pipeline")

_ULID_CHARS = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def chunk_id_for(article_version_id: int, seq: int) -> str:
    """确定性 chunk_id（26 位、ULID 字符集）：sha256(av:seq) 前缀编码。

    同一 (article_version_id, seq) 永远得到同一 id → ES 覆盖写，天然幂等。
    """
    digest = hashlib.sha256(f"{article_version_id}:{seq}".encode()).digest()
    bits = int.from_bytes(digest[:14], "big")
    out = []
    for _ in range(26):
        out.append(_ULID_CHARS[bits & 31])
        bits >>= 5
    return "".join(reversed(out))


def _as_str_list(tags: Any) -> list[str]:
    if tags is None:
        return []
    if isinstance(tags, str):
        import json

        try:
            parsed = json.loads(tags)
        except ValueError:
            return [tags]
        return [str(t) for t in parsed] if isinstance(parsed, list) else []
    return [str(t) for t in tags]


class IngestPipeline:
    def __init__(
        self,
        repo: KnowledgeRepository,
        embedding: AliyunEmbeddingClient,
        es: Any,
        chunk_max_tokens: int = 600,
        chunk_overlap_tokens: int = 80,
    ) -> None:
        self._repo = repo
        self._embedding = embedding
        self._es = es
        self._chunk_max_tokens = chunk_max_tokens
        self._chunk_overlap_tokens = chunk_overlap_tokens

    # ---------- article ----------

    def ingest_article(self, article_id: int, version_id: int | None = None) -> dict[str, Any]:
        article = self._repo.get_article(article_id, version_id)
        if article is None:
            return {"status": "skipped", "reason": "article not found", "chunks": 0}
        if article.get("status") != "published":
            # 非发布态内容不进入检索；顺手清掉旧文档
            self._es.delete_by_article_version(article["version_id"])
            return {"status": "skipped", "reason": "not published", "chunks": 0}

        parsed = parse_markdown(article["content_md"], title=article["title"])
        chunks = split_sections(
            parsed.sections,
            max_tokens=self._chunk_max_tokens,
            overlap=self._chunk_overlap_tokens,
        )
        if not chunks:
            self._es.delete_by_article_version(article["version_id"])
            return {"status": "ok", "chunks": 0}

        vectors = self._embedding.embed_documents([c.text for c in chunks])
        tags = _as_str_list(article.get("tags"))
        docs = [
            {
                "_id": chunk_id_for(article["version_id"], seq),
                "_source": {
                    "chunk_id": chunk_id_for(article["version_id"], seq),
                    "article_id": str(article["article_id"]),
                    "article_version_id": str(article["version_id"]),
                    "title": article["title"],
                    "section_path": c.section_path,
                    "content": c.text,
                    "locale": article["locale"],
                    "tags": tags,
                    "status": "published",
                    "seq": seq,
                    "embedding": vec,
                },
            }
            for seq, (c, vec) in enumerate(zip(chunks, vectors, strict=True))
        ]

        self._es.delete_by_article_version(article["version_id"])
        self._es.bulk_index(KB_ALIAS, docs)
        self._es.refresh(KB_ALIAS)
        log.info(
            "ingested article_id=%s version_id=%s chunks=%d locale=%s",
            article["article_id"],
            article["version_id"],
            len(docs),
            article["locale"],
        )
        return {"status": "ok", "chunks": len(docs)}

    # ---------- faq ----------

    def ingest_faq(self, faq_id: int) -> dict[str, Any]:
        faq = self._repo.get_faq(faq_id)
        if faq is None:
            return {"status": "skipped", "reason": "faq not found", "chunks": 0}
        self._es.delete_by_faq(faq_id)
        if faq.get("status") != "published":
            return {"status": "skipped", "reason": "not published", "chunks": 0}

        variants = faq.get("variants") or []
        answers_by_locale = {a["locale"]: a["answer_md"] for a in faq.get("answers") or []}
        if not variants:
            return {"status": "ok", "chunks": 0}

        texts = [v["question"] for v in variants]
        vectors = self._embedding.embed_documents(texts)
        docs = [
            {
                "_id": f"faq_{faq_id}_{i}",
                "_source": {
                    "faq_id": str(faq_id),
                    "locale": v["locale"],
                    "question": v["question"],
                    "answer_md": answers_by_locale.get(v["locale"], ""),
                    "category": faq.get("category"),
                    "status": "published",
                    "embedding": vec,
                },
            }
            for i, (v, vec) in enumerate(zip(variants, vectors, strict=True))
        ]
        self._es.bulk_index(FAQ_ALIAS, docs)
        self._es.refresh(FAQ_ALIAS)
        log.info("ingested faq_id=%s variants=%d", faq_id, len(docs))
        return {"status": "ok", "chunks": len(docs)}
