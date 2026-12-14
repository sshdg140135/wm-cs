"""FAQ 匹配（M2-T2.6，design.md §7.3 / 方案 §6.2）。

top-1 相似度：
- ≥ direct_threshold（默认 0.86）→ 直接返回该语言答案（不经过生成模型）；
- [suggest_threshold, direct_threshold)（默认 0.72）→ 只作为「猜你想问」引导项 + 进入 RAG；
- < suggest_threshold → 未命中。
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Protocol

log = logging.getLogger("app.retrieval.faq")

FAQ_INDEX = "faq_variants"
DEFAULT_DIRECT_THRESHOLD = 0.86
DEFAULT_SUGGEST_THRESHOLD = 0.72
MAX_SUGGESTIONS = 3


class FaqEsLike(Protocol):
    def faq_knn_search(self, vector: list[float], locale: str, k: int) -> list[dict]: ...


class EmbeddingLike(Protocol):
    def embed_query(self, text: str) -> list[float]: ...


@dataclass
class Suggestion:
    faq_id: str
    question: str
    score: float


@dataclass
class FaqResult:
    decision: str  # direct | suggest | miss
    faq_id: str | None = None
    answer_md: str | None = None
    locale: str | None = None
    score: float = 0.0
    suggestions: list[Suggestion] = field(default_factory=list)


class FaqMatcher:
    def __init__(
        self,
        es: FaqEsLike,
        embedding: EmbeddingLike,
        direct_threshold: float = DEFAULT_DIRECT_THRESHOLD,
        suggest_threshold: float = DEFAULT_SUGGEST_THRESHOLD,
        top_k: int = 5,
        max_suggestions: int = MAX_SUGGESTIONS,
    ) -> None:
        self._es = es
        self._embedding = embedding
        self._direct = direct_threshold
        self._suggest = suggest_threshold
        self._top_k = top_k
        self._max_suggestions = max_suggestions

    def match(self, query: str, locale: str) -> FaqResult:
        vector = self._embedding.embed_query(query)
        hits = self._es.faq_knn_search(vector, locale, self._top_k)
        if not hits:
            return FaqResult(decision="miss")

        best = hits[0]
        best_score = float(best["_score"])
        source = best.get("_source", {})

        if best_score >= self._direct:
            return FaqResult(
                decision="direct",
                faq_id=str(source.get("faq_id")),
                answer_md=source.get("answer_md"),
                locale=source.get("locale"),
                score=best_score,
            )

        if best_score >= self._suggest:
            suggestions = [
                Suggestion(
                    faq_id=str(h.get("_source", {}).get("faq_id")),
                    question=h.get("_source", {}).get("question", ""),
                    score=float(h["_score"]),
                )
                for h in hits[: self._max_suggestions]
                if float(h["_score"]) >= self._suggest
            ]
            return FaqResult(decision="suggest", score=best_score, suggestions=suggestions)

        return FaqResult(decision="miss", score=best_score)

    def thresholds(self) -> dict[str, Any]:
        return {"direct": self._direct, "suggest": self._suggest}
