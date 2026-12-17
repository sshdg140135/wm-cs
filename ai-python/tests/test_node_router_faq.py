"""T2.11 验收：规则路由 + FAQ 直答（不产生生成调用）。"""

from app.graph.nodes import faq_fast, route_node
from app.llm.providers.base import ChatResult


class CountingGateway:
    def __init__(self) -> None:
        self.calls = 0

    async def chat(self, task: str, messages: list[dict], **kwargs) -> ChatResult:
        self.calls += 1
        return ChatResult(text="model answer", model="m")

    async def stream(self, task: str, messages: list[dict], **kwargs):
        self.calls += 1
        yield type("C", (), {"delta": "model answer", "done": False, "result": None})()
        yield type(
            "C",
            (),
            {"delta": "", "done": True, "result": ChatResult(text="model answer", model="m")},
        )()


def _state(**over) -> dict:
    state = {
        "intent": "other",
        "entities": {},
        "faq_hit": None,
        "config": {},
        "reply_locale": "en_US",
        "stream_events": [],
    }
    state.update(over)
    return state


def test_route_handoff_for_request_human() -> None:
    assert route_node.run(_state(intent="request_human"), None)["route"] == "handoff"


def test_route_faq_when_direct_hit_above_threshold() -> None:
    state = _state(faq_hit={"decision": "direct", "score": 0.91})
    assert route_node.run(state, None)["route"] == "faq"


def test_route_ignores_faq_when_score_below_config_threshold() -> None:
    state = _state(
        faq_hit={"decision": "direct", "score": 0.91},
        config={"thresholds": {"faq_direct_answer": 0.95}},
    )
    assert route_node.run(state, None)["route"] == "rag"


def test_route_tool_requires_tracking_no() -> None:
    assert (
        route_node.run(_state(intent="tracking_status", entities={"tracking_no": "UAE1"}), None)[
            "route"
        ]
        == "tool"
    )
    assert route_node.run(_state(intent="tracking_status"), None)["route"] == "rag"


def test_route_smalltalk_and_default_rag() -> None:
    assert route_node.run(_state(intent="greeting"), None)["route"] == "smalltalk"
    assert route_node.run(_state(intent="customs_duty"), None)["route"] == "rag"


async def test_faq_fast_answers_without_generation_call() -> None:
    gateway = CountingGateway()
    state = _state(
        faq_hit={
            "decision": "direct",
            "faq_id": "7",
            "answer_md": "You can track via the tracking page.",
            "locale": "en_US",
            "score": 0.9,
            "question": "How to track?",
        }
    )
    out = await faq_fast.run(state, deps=type("D", (), {"gateway": gateway})())
    assert gateway.calls == 0
    assert out["answer"] == "You can track via the tracking page."
    assert out["citations"][0]["faqId"] == "7"


async def test_faq_fast_translates_when_locale_differs() -> None:
    class FakeTranslator:
        async def translate(self, text: str, target_locale: str, source_locale=None) -> str:
            return f"[{target_locale}] {text}"

    state = _state(
        reply_locale="ar_SA",
        reply_lang="ar",
        faq_hit={
            "decision": "direct",
            "faq_id": "7",
            "answer_md": "English answer",
            "locale": "en_US",
        },
    )
    out = await faq_fast.run(state, deps=type("D", (), {"translator": FakeTranslator()})())
    assert out["answer"].startswith("[ar]")


async def test_faq_fast_translation_failure_keeps_original() -> None:
    class BrokenTranslator:
        async def translate(self, text: str, target_locale: str, source_locale=None) -> str:
            raise RuntimeError("down")

    state = _state(
        reply_locale="ar_SA",
        reply_lang="ar",
        faq_hit={"faq_id": "7", "answer_md": "English answer", "locale": "en_US"},
    )
    out = await faq_fast.run(state, deps=type("D", (), {"translator": BrokenTranslator()})())
    assert out["answer"] == "English answer"
