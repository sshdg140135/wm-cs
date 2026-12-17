"""T2.12 验收：rag_answer 检索 → prompt → 流式生成 → groundedness；低分走 no_answer。"""

from collections.abc import AsyncIterator

from app.graph.nodes.rag_answer import build_context, run
from app.llm.providers.base import ChatResult, StreamChunk


class FakeRetriever:
    def __init__(self, chunks: list[dict] | Exception) -> None:
        self._chunks = chunks
        self.calls: list[dict] = []

    def search(self, query: str, top_n: int = 20) -> list[dict]:
        self.calls.append({"query": query, "top_n": top_n})
        if isinstance(self._chunks, Exception):
            raise self._chunks
        return self._chunks


class FakeGateway:
    def __init__(self, text: str, fail: bool = False) -> None:
        self.text = text
        self.fail = fail
        self.messages: list[dict] = []

    async def stream(self, task: str, messages: list[dict], **kwargs) -> AsyncIterator[StreamChunk]:
        self.messages = messages
        if self.fail:
            raise RuntimeError("llm down")
        half = len(self.text) // 2
        yield StreamChunk(delta=self.text[:half])
        yield StreamChunk(delta=self.text[half:])
        yield StreamChunk(done=True, result=ChatResult(text=self.text, model="m"))


def _chunks() -> list[dict]:
    return [
        {
            "chunk_id": "c1",
            "title": "Tracking guide",
            "section_path": "Tracking > How to track",
            "content": "Track your parcel on the tracking page.",
            "article_id": 3,
        },
        {
            "chunk_id": "c2",
            "title": "Delivery FAQ",
            "section_path": "Delivery",
            "content": "Delivery takes 5-8 days.",
            "article_id": 4,
        },
    ]


def _deps(retriever, gateway, reranker=None) -> object:
    return type("D", (), {"retriever": retriever, "gateway": gateway, "reranker": reranker})()


def _state() -> dict:
    return {
        "user_text": "how do I track?",
        "reply_locale": "en_US",
        "history": [],
        "stream_events": [],
    }


def test_build_context_numbers_chunks_with_titles() -> None:
    ctx = build_context(_chunks())
    assert "[1] Tracking guide / Tracking > How to track" in ctx
    assert "[2] Delivery FAQ" in ctx


async def test_answer_with_citations_and_groundedness_ok() -> None:
    gateway = FakeGateway("Use the tracking page. Source: Tracking guide")
    out = await run(_state(), _deps(FakeRetriever(_chunks()), gateway))
    assert out["answer"].startswith("Use the tracking page.")
    assert out["groundedness"] == 1.0
    assert len(out["citations"]) == 2
    assert out["citations"][0]["articleId"] == 3


async def test_prompt_includes_context_and_reply_language() -> None:
    gateway = FakeGateway("ok")
    await run(_state(), _deps(FakeRetriever(_chunks()), gateway))
    system = gateway.messages[0]["content"]
    assert "Track your parcel" in system
    assert "English" in system


async def test_prompt_follows_chinese_reply_language() -> None:
    gateway = FakeGateway("ok")
    await run({**_state(), "reply_lang": "zh"}, _deps(FakeRetriever(_chunks()), gateway))
    assert "Simplified Chinese" in gateway.messages[0]["content"]


async def test_no_answer_token_yields_low_groundedness() -> None:
    gateway = FakeGateway("NO_ANSWER")
    out = await run(_state(), _deps(FakeRetriever(_chunks()), gateway))
    assert out["groundedness"] == 0.0
    assert out["answer"] == ""
    assert out["citations"] == []


async def test_empty_retrieval_skips_generation() -> None:
    gateway = FakeGateway("should not be called")
    out = await run(_state(), _deps(FakeRetriever([]), gateway))
    assert out["groundedness"] == 0.0
    assert gateway.messages == []


async def test_retriever_failure_degrades_to_no_answer() -> None:
    gateway = FakeGateway("unused")
    out = await run(_state(), _deps(FakeRetriever(RuntimeError("es down")), gateway))
    assert out["chunks"] == []
    assert out["groundedness"] == 0.0


async def test_generation_failure_degrades_to_no_answer() -> None:
    out = await run(_state(), _deps(FakeRetriever(_chunks()), FakeGateway("x", fail=True)))
    assert out["answer"] == ""
    assert out["groundedness"] == 0.0


async def test_rerank_limits_context_to_six() -> None:
    class FakeReranker:
        def __init__(self) -> None:
            self.called_with: dict = {}

        def rerank(self, query: str, chunks: list[dict], top_n: int) -> list[dict]:
            self.called_with = {"query": query, "n": len(chunks), "top_n": top_n}
            return chunks[:top_n]

    reranker = FakeReranker()
    many = [
        {"chunk_id": f"c{i}", "title": f"t{i}", "content": f"c{i}", "article_id": i}
        for i in range(20)
    ]
    out = await run(_state(), _deps(FakeRetriever(many), FakeGateway("answer"), reranker=reranker))
    assert reranker.called_with == {"query": "how do I track?", "n": 20, "top_n": 6}
    assert len(out["chunks"]) == 6
