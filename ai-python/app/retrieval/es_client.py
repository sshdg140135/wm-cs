"""ES 读写客户端（M1-T1.9）：双索引（kb_chunks / faq_variants 别名）+ bulk/删除/refresh。"""

from __future__ import annotations

import logging
from typing import Any

from elasticsearch import Elasticsearch, helpers

log = logging.getLogger("app.retrieval.es")

KB_ALIAS = "kb_chunks"
FAQ_ALIAS = "faq_variants"


class EsClient:
    def __init__(self, url: str) -> None:
        self._es = Elasticsearch(url, request_timeout=30)

    def bulk_index(self, index: str, docs: list[dict[str, Any]]) -> None:
        if not docs:
            return
        actions = [
            {"_op_type": "index", "_index": index, "_id": d["_id"], "_source": d["_source"]}
            for d in docs
        ]
        helpers.bulk(self._es, actions)

    def delete_by_article_version(self, article_version_id: int) -> None:
        self._es.delete_by_query(
            index=KB_ALIAS,
            query={"term": {"article_version_id": str(article_version_id)}},
            refresh=True,
            conflicts="proceed",
        )

    def delete_by_faq(self, faq_id: int) -> None:
        self._es.delete_by_query(
            index=FAQ_ALIAS,
            query={"term": {"faq_id": str(faq_id)}},
            refresh=True,
            conflicts="proceed",
        )

    def refresh(self, index: str) -> None:
        self._es.indices.refresh(index=index)

    def close(self) -> None:
        self._es.close()
