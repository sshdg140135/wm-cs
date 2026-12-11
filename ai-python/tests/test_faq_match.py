"""T2.6 验收：FAQ 匹配 top-1 ≥ 0.86 直答；[0.72, 0.86) 返回引导项；< 0.72 未命中。"""

from app.retrieval.faq import FaqMatcher, FaqResult


class FakeEs:
    def __init__(self, hits: list[dict]) -> None:
        self.hits = hits
        self.kwargs: dict = {}

    def faq_knn_search(self, vector: list[float], locale: str, k: int) -> list[dict]:
        self.kwargs = {"locale": locale, "k": k}
        return self.hits


class FakeEmbedding:
    def embed_query(self, text: str) -> list[float]:
        return [0.1] * 1024


def _hit(score: float, question: str = "q", answer: str = "a", locale: str = "en_US") -> dict:
    return {
        "_id": "faq_1_0",
        "_score": score,
        "_source": {
            "faq_id": "1",
            "locale": locale,
            "question": question,
            "answer_md": answer,
            "status": "published",
        },
    }


def _matcher(hits: list[dict], direct: float = 0.86, suggest: float = 0.72) -> FaqMatcher:
    return FaqMatcher(
        es=FakeEs(hits),
        embedding=FakeEmbedding(),
        direct_threshold=direct,
        suggest_threshold=suggest,
    )


def test_high_score_returns_direct_answer() -> None:
    r = _matcher([_hit(0.92)]).match("how to track", locale="en_US")
    assert isinstance(r, FaqResult)
    assert r.decision == "direct"
    assert r.answer_md == "a"
    assert r.faq_id == "1"


def test_mid_score_returns_suggestions_only() -> None:
    r = _matcher([_hit(0.80, question="Where is my parcel?")]).match("tracking?", locale="en_US")
    assert r.decision == "suggest"
    assert r.answer_md is None
    assert r.suggestions[0].question == "Where is my parcel?"


def test_low_score_is_miss() -> None:
    r = _matcher([_hit(0.60)]).match("wifi password", locale="en_US")
    assert r.decision == "miss"
    assert r.answer_md is None


def test_no_hits_is_miss() -> None:
    assert _matcher([]).match("hi", locale="en_US").decision == "miss"


def test_suggestions_capped_at_3() -> None:
    hits = [_hit(0.75 + i * 0.01, question=f"q{i}") for i in range(5)]
    r = _matcher(hits).match("q", locale="en_US")
    assert r.decision == "suggest"
    assert len(r.suggestions) == 3


def test_matches_locale_filter_passed_to_es() -> None:
    m = _matcher([_hit(0.9)])
    m.match("q", locale="ar_SA")
    assert m._es.kwargs["locale"] == "ar_SA"
