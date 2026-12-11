"""ES 读写客户端：双索引（kb_chunks / faq_variants 别名）+ 摄取写与检索读（M1-T1.9 / M2-T2.4）。"""

from __future__ import annotations

import logging
from typing import Any

from elasticsearch import Elasticsearch, helpers

log = logging.getLogger("app.retrieval.es")

KB_ALIAS = "kb_chunks"
FAQ_ALIAS = "faq_variants"


def _filter_clauses(filters: dict[str, Any]) -> list[dict]:
    clauses: list[dict] = []
    for key, value in filters.items():
        if value is None:
            continue
        if isinstance(value, list):
            clauses.append({"terms": {key: value}})
        else:
            clauses.append({"term": {key: value}})
    return clauses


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

    # ---------- 检索读（M2-T2.4） ----------

    def knn_search(self, index: str, vector: list[float], k: int, filters: dict) -> list[dict]:
        """kNN 近邻召回（filter 语义按方案 §6.2：published + 生效时间覆盖当下）。"""
        resp = self._es.search(
            index=index,
            size=k,
            knn={
                "field": "embedding",
                "query_vector": vector,
                "k": k,
                "num_candidates": max(k * 2, 100),
                "filter": _filter_clauses(filters),
            },
            source_excludes=["embedding"],
        )
        return resp["hits"]["hits"]

    def bm25_search(self, index: str, query: str, k: int, filters: dict) -> list[dict]:
        resp = self._es.search(
            index=index,
            size=k,
            query={
                "bool": {
                    "must": [
                        {
                            "multi_match": {
                                "query": query,
                                "fields": ["title^2", "content", "section_path"],
                            }
                        }
                    ],
                    "filter": _filter_clauses(filters),
                }
            },
            source_excludes=["embedding"],
        )
        return resp["hits"]["hits"]

    def faq_knn_search(self, vector: list[float], locale: str, k: int) -> list[dict]:
        """FAQ 问法匹配（M2-T2.6）：同 locale + published。"""
        resp = self._es.search(
            index=FAQ_ALIAS,
            size=k,
            knn={
                "field": "embedding",
                "query_vector": vector,
                "k": k,
                "num_candidates": max(k * 5, 50),
                "filter": [
                    {"term": {"status": "published"}},
                    {"term": {"locale": locale}},
                ],
            },
            source_excludes=["embedding"],
        )
        return resp["hits"]["hits"]

    def close(self) -> None:
        self._es.close()
