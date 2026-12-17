"""T2.10 验收：understand 结构化输出、schema 校验与降级路径。"""

from typing import Any

from app.graph.nodes.understand import _extract_json, _normalize, rule_intent, run
from app.llm.providers.base import ChatResult


class FakeGateway:
    def __init__(self, replies: list[Any]) -> None:
        self.replies = list(replies)
        self.calls = 0

    async def chat(self, task: str, messages: list[dict], **kwargs) -> ChatResult:
        self.calls += 1
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return ChatResult(text=reply, model="m")


def _state(text: str) -> dict:
    return {"user_text": text, "entities": {}, "stream_events": []}


def test_extract_json_picks_object_from_wrapping_text() -> None:
    assert _extract_json('sure: {"intent":"greeting","sentiment":0.2} done')["intent"] == (
        "greeting"
    )


def test_normalize_rejects_unknown_intent_and_clamps_sentiment() -> None:
    out = _normalize({"intent": "not_a_real_intent", "sentiment": 7})
    assert out["intent"] == "other"
    assert out["sentiment"] == 1.0


async def test_rule_fast_path_skips_llm() -> None:
    gateway = FakeGateway([])
    out = await run(_state("hello there"), deps=type("D", (), {"gateway": gateway})())
    assert out["intent"] == "greeting"
    assert gateway.calls == 0


async def test_rule_request_human() -> None:
    gateway = FakeGateway([])
    out = await run(_state("I want to talk to a human"), deps=type("D", (), {"gateway": gateway})())
    assert out["intent"] == "request_human"


async def test_llm_output_parsed_and_entities_merged() -> None:
    gateway = FakeGateway(
        ['{"intent":"tracking_status","entities":{"tracking_no":"UAE1"},"sentiment":-0.4}']
    )
    state = _state("where is UAE1?")
    state["entities"] = {"tracking_no": "OLD"}
    out = await run(state, deps=type("D", (), {"gateway": gateway})())
    assert out["intent"] == "tracking_status"
    assert out["sentiment"] == -0.4
    assert out["entities"]["tracking_no"] == "UAE1"


async def test_bad_json_retries_once_then_succeeds() -> None:
    gateway = FakeGateway(["not json at all", '{"intent":"customs_duty"}'])
    out = await run(_state("how much duty"), deps=type("D", (), {"gateway": gateway})())
    assert gateway.calls == 2
    assert out["intent"] == "customs_duty"


async def test_bad_json_twice_degrades_to_other() -> None:
    gateway = FakeGateway(["nope", "still nope"])
    out = await run(_state("something odd"), deps=type("D", (), {"gateway": gateway})())
    assert gateway.calls == 2
    assert out["intent"] == "other"


async def test_missing_gateway_degrades_to_other() -> None:
    out = await run(_state("something"), deps=type("D", (), {})())
    assert out["intent"] == "other"


def test_rule_intent_recognizes_smalltalk() -> None:
    assert rule_intent("thanks a lot") == "smalltalk"
    assert rule_intent("what is the status") is None


def test_rule_intent_detects_tracking_number() -> None:
    assert rule_intent("track UAE1000000002") == "tracking_status"
    assert rule_intent("where is UAE1000000002") == "tracking_status"
    assert rule_intent("when will UAE1000000002 arrive") == "delivery_estimate"


class _FaqMatcher:
    def __init__(self, decision: str = "direct") -> None:
        self.decision = decision
        self.calls = 0

    def match(self, text: str):
        self.calls += 1
        from app.retrieval.faq import FaqResult

        return FaqResult(
            decision=self.decision,
            faq_id="3" if self.decision == "direct" else None,
            answer_md="Standard delivery takes 5-10 business days."
            if self.decision == "direct"
            else None,
            score=0.93,
        )


async def test_faq_direct_skips_intent_llm() -> None:
    gateway = FakeGateway([])
    matcher = _FaqMatcher("direct")
    deps = type("D", (), {"gateway": gateway, "faq_matcher": matcher})()
    out = await run(_state("How long does delivery take?"), deps=deps)
    assert gateway.calls == 0  # 跳过了意图分类 LLM
    assert out["faq_hit"]["decision"] == "direct"
    assert out["faq_hit"]["faq_id"] == "3"


async def test_faq_miss_still_calls_intent_llm() -> None:
    gateway = FakeGateway(['{"intent":"customs_duty"}'])
    matcher = _FaqMatcher("miss")
    deps = type("D", (), {"gateway": gateway, "faq_matcher": matcher})()
    out = await run(_state("customs duty question"), deps=deps)
    assert matcher.calls == 1
    assert gateway.calls == 1
    assert out["intent"] == "customs_duty"
    # 预检结果回写（miss 也写），route 节点据此跳过重复匹配
    assert out["faq_hit"]["decision"] == "miss"
