"""T2.14 验收：smalltalk / no_answer / handoff（短路）/
postprocess（语言校验 + 翻译）/ guard_output。"""

from app.graph.nodes import guard_output, handoff_node, no_answer, postprocess, smalltalk
from app.llm.providers.base import ChatResult


class FakeGateway:
    def __init__(self, text: str | Exception = "model reply") -> None:
        self.text = text

    async def chat(self, task: str, messages: list[dict], **kwargs) -> ChatResult:
        if isinstance(self.text, Exception):
            raise self.text
        return ChatResult(text=self.text, model="m")


def _deps(**over) -> object:
    base = {"gateway": None, "translator": None}
    base.update(over)
    return type("D", (), base)()


# ---------- smalltalk ----------


async def test_smalltalk_uses_model_reply() -> None:
    out = await smalltalk.run(
        {"user_text": "hi", "reply_locale": "en_US", "stream_events": []},
        _deps(gateway=FakeGateway("Hello! How can I help?")),
    )
    assert out["answer"] == "Hello! How can I help?"


async def test_smalltalk_gateway_failure_uses_fallback_template() -> None:
    out = await smalltalk.run(
        {"user_text": "hi", "reply_locale": "ar_SA", "stream_events": []},
        _deps(gateway=FakeGateway(RuntimeError("down"))),
    )
    assert out["answer"]  # 阿语兜底话术


# ---------- no_answer ----------


def test_no_answer_template_with_suggestions() -> None:
    out = no_answer.run(
        {
            "reply_locale": "en_US",
            "suggestions": [{"question": "How long does delivery take?"}],
            "stream_events": [],
        },
        None,
    )
    assert "couldn't find" in out["answer"]
    assert "Did you mean:" in out["answer"]
    assert "How long does delivery take?" in out["answer"]
    assert out["citations"] == []


def test_no_answer_arabic_template() -> None:
    out = no_answer.run({"reply_locale": "ar_SA", "stream_events": []}, None)
    assert "لم أتمكن" in out["answer"]


# ---------- handoff ----------


def test_handoff_short_circuits_with_none() -> None:
    out = handoff_node.run({"reply_locale": "en_US", "stream_events": []}, None)
    assert "Human support isn't available" in out["answer"]
    assert out["handoff"] is None


# ---------- postprocess ----------


async def test_postprocess_masks_tracking_no() -> None:
    out = await postprocess.run(
        {
            "answer": "Your parcel UAE1000000001 is in transit.",
            "reply_locale": "en_US",
            "stream_events": [],
        },
        _deps(),
    )
    assert "UAE1000000001" not in out["answer"]
    assert "UAE1" in out["answer"]
    assert out["answer"].startswith("Your parcel UAE1")


async def test_postprocess_translates_when_locale_mismatch() -> None:
    class FakeTranslator:
        def __init__(self) -> None:
            self.args: tuple = ()

        async def translate(self, text: str, target_locale: str, source_locale=None) -> str:
            self.args = (target_locale, source_locale)
            return "مرحبا بك"

    translator = FakeTranslator()
    out = await postprocess.run(
        {"answer": "Welcome aboard", "reply_locale": "ar_SA", "stream_events": []},
        _deps(translator=translator),
    )
    assert out["answer"] == "مرحبا بك"
    assert translator.args == ("ar_SA", "en_US")


async def test_postprocess_skips_translation_when_locale_matches() -> None:
    class FailIfCalled:
        async def translate(self, *a, **k):
            raise AssertionError("should not translate")

    out = await postprocess.run(
        {"answer": "Hello there", "reply_locale": "en_US", "stream_events": []},
        _deps(translator=FailIfCalled()),
    )
    assert out["answer"] == "Hello there"


async def test_postprocess_translation_failure_keeps_original() -> None:
    class Broken:
        async def translate(self, *a, **k):
            raise RuntimeError("down")

    out = await postprocess.run(
        {"answer": "Welcome", "reply_locale": "ar_SA", "stream_events": []},
        _deps(translator=Broken()),
    )
    assert out["answer"] == "Welcome"


# ---------- guard_output ----------


def test_guard_output_softens_promises() -> None:
    out = guard_output.run(
        {"answer": "We guarantee delivery tomorrow.", "reply_locale": "en_US", "stream_events": []},
        None,
    )
    assert "guarantee" not in out["answer"].lower()
    assert "expect" in out["answer"].lower()


def test_guard_output_appends_disclaimer_once() -> None:
    state = {
        "answer": "Delivery usually takes 5 days.",
        "reply_locale": "en_US",
        "route": "rag",
        "groundedness": 1.0,
        "stream_events": [],
    }
    first = guard_output.run(state, None)
    assert "approximate" in first["answer"]
    second = guard_output.run({**state, "answer": first["answer"], "stream_events": []}, None)
    assert second["answer"] == first["answer"]  # 幂等


def test_guard_output_smalltalk_gets_no_disclaimer() -> None:
    out = guard_output.run(
        {
            "answer": "Hi! I can help with tracking and delivery time.",
            "reply_locale": "en_US",
            "route": "smalltalk",
            "stream_events": [],
        },
        None,
    )
    assert "approximate" not in out["answer"]


def test_guard_output_empty_answer_untouched() -> None:
    out = guard_output.run({"answer": "", "reply_locale": "en_US", "stream_events": []}, None)
    assert "answer" not in out
