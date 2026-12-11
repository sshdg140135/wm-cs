"""T2.4 / T2.6 接口验收：POST /internal/rag/query 与 /internal/rag/faq-match。"""

from fastapi.testclient import TestClient

from app.main import app
from app.retrieval.faq import FaqResult, Suggestion
from app.routers import rag as rag_module
from app.settings import get_settings

TOKEN = {"X-Internal-Token": get_settings().internal_token}


class FakeRetriever:
    def search(self, query: str, locale: str, top_n: int = 20) -> list[dict]:
        return [
            {
                "chunk_id": "c1",
                "title": "Tracking guide",
                "section_path": "Tracking",
                "content": f"content for {query}",
                "article_id": 3,
                "_score": 0.5,
            }
        ][:top_n]


class FakeMatcher:
    def match(self, query: str, locale: str) -> FaqResult:
        if "track" in query:
            return FaqResult(
                decision="direct",
                faq_id="7",
                answer_md="Use the tracking page.",
                locale=locale,
                score=0.91,
            )
        return FaqResult(
            decision="suggest",
            score=0.80,
            suggestions=[Suggestion(faq_id="8", question="How long is delivery?", score=0.80)],
        )


def _client_with(monkeypatch) -> TestClient:
    deps = type("D", (), {"retriever": FakeRetriever(), "faq_matcher": FakeMatcher()})()
    monkeypatch.setattr(rag_module, "_retrieval_deps", deps)
    return TestClient(app)


def test_query_returns_chunks_with_source(monkeypatch) -> None:
    client = _client_with(monkeypatch)
    resp = client.post(
        "/internal/rag/query",
        json={"query": "how to track", "locale": "en_US", "topK": 5},
        headers=TOKEN,
    )
    assert resp.status_code == 200
    chunks = resp.json()["chunks"]
    assert chunks[0]["title"] == "Tracking guide"
    assert chunks[0]["chunk_id"] == "c1"


def test_query_requires_internal_token() -> None:
    client = TestClient(app)
    resp = client.post("/internal/rag/query", json={"query": "x", "locale": "en_US"})
    assert resp.status_code == 401


def test_faq_match_direct(monkeypatch) -> None:
    client = _client_with(monkeypatch)
    resp = client.post(
        "/internal/rag/faq-match",
        json={"query": "how to track my parcel", "locale": "en_US"},
        headers=TOKEN,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["decision"] == "direct"
    assert body["faqId"] == "7"
    assert body["answerMd"] == "Use the tracking page."
    assert body["score"] == 0.91


def test_faq_match_suggest(monkeypatch) -> None:
    client = _client_with(monkeypatch)
    resp = client.post(
        "/internal/rag/faq-match",
        json={"query": "delivery time?", "locale": "en_US"},
        headers=TOKEN,
    )
    body = resp.json()
    assert body["decision"] == "suggest"
    assert body["suggestions"][0]["faqId"] == "8"
    assert body["answerMd"] is None


def test_retrieval_deps_unavailable_returns_503(monkeypatch) -> None:
    monkeypatch.setattr(rag_module, "_retrieval_deps", None)
    client = TestClient(app)
    resp = client.post("/internal/rag/query", json={"query": "x", "locale": "en_US"}, headers=TOKEN)
    assert resp.status_code == 503
