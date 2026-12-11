"""混合检索（M2-T2.4，方案 §6.2）：ES kNN top-40 + BM25 top-40 → RRF 融合 → top-N。

RRF: score(d) = Σ_i 1/(k + rank_i(d))，k=60。
同语种片段加权（x1.05），体现 design.md §7.4 的「同 locale 内容 > 跨语」优先级。
"""

from __future__ import annotations

import logging
from typing import Any, Protocol

log = logging.getLogger("app.retrieval.hybrid")

RRF_K = 60
DEFAULT_TOPK_EACH = 40
DEFAULT_TOP_N = 20
SAME_LOCALE_BOOST = 1.05


class SearchEsLike(Protocol):
    def knn_search(self, index: str, vector: list[float], k: int, filters: dict) -> list[dict]: ...

    def bm25_search(self, index: str, query: str, k: int, filters: dict) -> list[dict]: ...


class EmbeddingLike(Protocol):
    def embed_query(self, text: str) -> list[float]: ...


def rrf_fuse(rankings: list[list[dict]], k: int = RRF_K) -> list[dict]:
    """把多路排序结果按 RRF 融合；同 id 合并 _source，score 累加。"""
    merged: dict[str, dict[str, Any]] = {}
    for ranking in rankings:
        for rank, hit in enumerate(ranking, start=1):
            cid = str(hit["_id"])
            entry = merged.setdefault(cid, {"chunk_id": cid, "score": 0.0, "_source": {}})
            entry["score"] += 1.0 / (k + rank)
            entry["_source"] = {**hit.get("_source", {}), **entry["_source"]}
    for entry in merged.values():
        entry.update({k2: v2 for k2, v2 in entry.pop("_source").items() if k2 not in entry})
    return sorted(merged.values(), key=lambda e: e["score"], reverse=True)


class HybridRetriever:
    def __init__(
        self,
        es: SearchEsLike,
        embedding: EmbeddingLike,
        index: str = "kb_chunks",
        top_k_each: int = DEFAULT_TOPK_EACH,
    ) -> None:
        self._es = es
        self._embedding = embedding
        self._index = index
        self._top_k_each = top_k_each

    def search(
        self, query: str, locale: str, top_n: int = DEFAULT_TOP_N, tags: list[str] | None = None
    ) -> list[dict]:
        filters: dict[str, Any] = {"status": "published"}
        if tags:
            filters["tags"] = tags
        try:
            vector = self._embedding.embed_query(query)
            knn = self._es.knn_search(self._index, vector, self._top_k_each, filters)
        except Exception as e:
            log.warning("knn search failed, falling back to bm25 only: %s", e)
            knn = []
        try:
            bm25 = self._es.bm25_search(self._index, query, self._top_k_each, filters)
        except Exception as e:
            log.warning("bm25 search failed, falling back to knn only: %s", e)
            bm25 = []
        if not knn and not bm25:
            return []

        fused = rrf_fuse([knn, bm25])
        for item in fused:
            if item.get("locale") == locale:
                item["score"] *= SAME_LOCALE_BOOST
        fused.sort(key=lambda e: e["score"], reverse=True)
        return fused[:top_n]
