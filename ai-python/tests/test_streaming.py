"""T4.3 验收：rag_answer 真流式（custom stream 实时下发 delta）。

覆盖：
- 流式路径：delta 实时下发，路由层不重复补发，拼接 == completed.reply；
- NO_ANSWER 哨兵不外发（低 groundedness 走 no_answer 分支）；
- 无 stream writer（节点被直接调用）时退化为整段下发（原行为）。
"""

from collections.abc import AsyncIterator

from fastapi.testclient import TestClient

from app.graph.nodes.rag_answer import run as rag_run
from app.llm.providers.base import ChatResult, StreamChunk
from app.main import app
from app.routers import respond as respond_module


class FakeRetriever:
    def search(self, query: str, top_n: int = 20) -> list[dict]:
        return [
            {
                "chunk_id": "c1",
                "title": "Delivery times",
                "section_path": "intro",
                "content": "Delivery to UAE usually takes 3-5 days.",
            }
        ]


class FakeGateway:
    def __init__(self, text: str) -> None:
        self.text = text

    async def stream(self, task: str, messages: list[dict], **kwargs) -> AsyncIterator[StreamChunk]:
        half = len(self.text) // 2
        yield StreamChunk(delta=self.text[:half])
        yield StreamChunk(delta=self.text[half:])
        yield StreamChunk(done=True, result=ChatResult(text=self.text, model="m"))


class FakeDeps:
    def __init__(self, text: str) -> None:
        self.retriever = FakeRetriever()
        self.reranker = None
        self.gateway = FakeGateway(text)
        self.faq_matcher = None
        self.translator = None
        self.tool_client = None


def _sse_events(text: str) -> list[tuple[str, dict]]:
    import json

    events = []
    for block in text.split("\n\n"):
        name, data = None, None
        for line in block.strip().split("\n"):
            if line.startswith("event: "):
                name = line[len("event: ") :]
            elif line.startswith("data: "):
                data = json.loads(line[len("data: ") :])
        if name:
            events.append((name, data or {}))
    return events


def _post(monkeypatch, deps) -> list[tuple[str, dict]]:
    monkeypatch.setattr(respond_module, "_deps", deps)
    client = TestClient(app)
    with client.stream(
        "POST",
        "/internal/ai/respond",
        json={
            "conversationId": "c1",
            "botVersionId": 1,
            "replyLocale": "en_US",
            "supportedLocales": ["en_US", "ar_SA"],
            "message": {"type": "text", "text": "How long does delivery to UAE take?"},
            "history": [],
            "slots": {},
            "traceId": "t" * 32,
        },
        headers={"X-Internal-Token": respond_module.get_settings().internal_token},
    ) as resp:
        assert resp.status_code == 200
        body = "".join(resp.iter_text())
    return _sse_events(body)


def test_streamed_deltas_match_reply_without_duplication(monkeypatch) -> None:
    answer = "According to our shipping policy, delivery to UAE usually takes 3-5 days."
    events = _post(monkeypatch, FakeDeps(answer))
    names = [n for n, _ in events]
    assert names[0] == "message.started"
    assert names[-1] == "message.completed"

    deltas = [d for n, d in events if n == "message.delta"]
    assert len(deltas) >= 2  # 至少切成两段（真流式或多段下发），而不是整段一次
    completed = events[-1][1]
    joined = "".join(d["text"] for d in deltas)
    assert joined == completed["reply"]
    # guard_output 可能追加免责声明；流式内容必须完整保留且不重复
    assert completed["reply"].startswith(answer)
    assert joined.count(answer) == 1


def test_no_answer_sentinel_never_leaks(monkeypatch) -> None:
    events = _post(monkeypatch, FakeDeps("NO_ANSWER"))
    deltas = [d["text"] for n, d in events if n == "message.delta"]
    assert all("NO_ANSWER" not in t for t in deltas)
    completed = events[-1][1]
    assert "NO_ANSWER" not in (completed["reply"] or "")


def test_node_without_stream_context_returns_full_answer() -> None:
    import asyncio

    deps = FakeDeps("Full answer from model.")
    state = {"user_text": "q", "reply_lang": "en", "stream_events": []}
    result = asyncio.run(rag_run(state, deps))
    assert result["answer"] == "Full answer from model."
    assert result["answer_streamed"] is False
