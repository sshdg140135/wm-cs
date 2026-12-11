"""T2.7 验收：LangGraph 骨架端到端返回固定回复的 SSE 流（delta / done 事件）。"""

import json

from fastapi.testclient import TestClient

from app.graph.build import build_graph
from app.graph.state import BotState
from app.main import app
from app.routers import respond as respond_module


def _sse_events(text: str) -> list[tuple[str, dict]]:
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


class FakeDeps:
    """骨架测试：所有依赖为空实现，节点返回固定回复。"""

    class _Noop:
        def __getattr__(self, name):
            def _call(*args, **kwargs):
                return None

            return _call

    gateway = _Noop()
    retriever = _Noop()
    faq_matcher = _Noop()
    reranker = _Noop()
    translator = _Noop()
    tool_client = _Noop()


def test_graph_builds_and_compiles() -> None:
    graph = build_graph(FakeDeps())
    assert graph is not None


def test_respond_endpoint_streams_delta_and_done(monkeypatch) -> None:
    monkeypatch.setattr(respond_module, "_deps", FakeDeps())
    client = TestClient(app)
    with client.stream(
        "POST",
        "/internal/ai/respond",
        json={
            "conversationId": "c1",
            "botVersionId": 1,
            "replyLocale": "en_US",
            "supportedLocales": ["en_US", "ar_SA"],
            "message": {"type": "text", "text": "hello"},
            "history": [],
            "slots": {},
            "traceId": "t" * 32,
        },
        headers={"X-Internal-Token": respond_module.get_settings().internal_token},
    ) as resp:
        assert resp.status_code == 200
        assert "text/event-stream" in resp.headers["content-type"]
        body = "".join(resp.iter_text())

    events = _sse_events(body)
    names = [e[0] for e in events]
    assert names[0] == "message.started"
    assert "message.delta" in names
    assert names[-1] == "message.completed"
    completed = events[-1][1]
    assert completed["locale"] == "en_US"
    assert completed["reply"]
    text = "".join(d["text"] for n, d in events if n == "message.delta")
    assert text == completed["reply"]


def test_respond_requires_internal_token() -> None:
    client = TestClient(app)
    resp = client.post("/internal/ai/respond", json={})
    assert resp.status_code == 401


def test_state_accepts_minimal_input() -> None:
    state = BotState(
        conversation_id="c1",
        reply_locale="en_US",
        supported_locales=["en_US"],
        bot_version_id=1,
        user_text="hi",
        history=[],
        slots={},
        trace_id="t" * 32,
        config={},
    )
    assert state["user_text"] == "hi"
