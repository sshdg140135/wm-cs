"""T2.1 验收：LLM 网关档位路由、失败重试 1 次、降级模型。"""

from typing import Any

import pytest

from app.llm.gateway import LlmGateway, Tier
from app.llm.providers.base import ChatResult, ProviderError


class FakeProvider:
    """可编程 provider：按调用顺序返回结果/抛错，记录每次调用的 (model, messages)。"""

    def __init__(self, script: list[Any]) -> None:
        self.script = list(script)
        self.calls: list[dict] = []

    async def chat(self, model: str, messages: list[dict], **kwargs) -> ChatResult:
        self.calls.append({"model": model, "messages": messages, "kwargs": kwargs})
        step = self.script.pop(0)
        if isinstance(step, Exception):
            raise step
        return step


def _result(text: str = "hi", model: str = "m") -> ChatResult:
    return ChatResult(
        text=text,
        model=model,
        input_tokens=10,
        output_tokens=5,
        latency_ms=12,
    )


def _gateway(provider: FakeProvider) -> LlmGateway:
    return LlmGateway(
        provider=provider,
        models={
            Tier.SMALL: "small-model",
            Tier.MEDIUM: "medium-model",
            Tier.LARGE: "large-model",
            Tier.FALLBACK: "fallback-model",
        },
        retry_backoff=0.0,
    )


async def test_routes_task_to_configured_tier() -> None:
    provider = FakeProvider([_result()])
    gw = _gateway(provider)
    await gw.chat(task="intent", messages=[{"role": "user", "content": "x"}])
    assert provider.calls[0]["model"] == "small-model"

    provider2 = FakeProvider([_result(), _result(), _result()])
    gw2 = _gateway(provider2)
    await gw2.chat(task="rag_answer", messages=[])
    assert provider2.calls[0]["model"] == "large-model"
    await gw2.chat(task="translate", messages=[])
    assert provider2.calls[1]["model"] == "small-model"
    await gw2.chat(task="handoff_summary", messages=[])
    assert provider2.calls[2]["model"] == "medium-model"


async def test_unknown_task_defaults_to_small() -> None:
    provider = FakeProvider([_result()])
    await _gateway(provider).chat(task="something_new", messages=[])
    assert provider.calls[0]["model"] == "small-model"


async def test_retries_once_then_succeeds() -> None:
    provider = FakeProvider([ProviderError("boom"), _result("ok")])
    result = await _gateway(provider).chat(task="intent", messages=[])
    assert result.text == "ok"
    assert len(provider.calls) == 2
    assert provider.calls[0]["model"] == provider.calls[1]["model"] == "small-model"


async def test_falls_back_to_fallback_model_after_both_fail() -> None:
    provider = FakeProvider([ProviderError("a"), ProviderError("b"), _result("fallback ok")])
    result = await _gateway(provider).chat(task="rag_answer", messages=[])
    assert result.text == "fallback ok"
    assert [c["model"] for c in provider.calls] == [
        "large-model",
        "large-model",
        "fallback-model",
    ]
    assert result.fallback_used is True


async def test_raises_after_fallback_also_fails() -> None:
    provider = FakeProvider([ProviderError("a"), ProviderError("b"), ProviderError("c")])
    with pytest.raises(ProviderError):
        await _gateway(provider).chat(task="rag_answer", messages=[])


async def test_returns_usage_for_logging() -> None:
    provider = FakeProvider([_result()])
    result = await _gateway(provider).chat(
        task="intent", messages=[{"role": "user", "content": "x"}]
    )
    assert result.input_tokens == 10
    assert result.output_tokens == 5
    assert result.status == "ok"


async def test_translate_task_uses_small_tier_by_default() -> None:
    provider = FakeProvider([_result()])
    await _gateway(provider).chat(task="translate", messages=[])
    assert provider.calls[0]["model"] == "small-model"


async def test_observer_receives_result_on_success() -> None:
    from app.llm.gateway import CallObserver

    class Recorder(CallObserver):
        def __init__(self) -> None:
            self.calls: list[tuple[str, object]] = []

        def on_call(self, task, result):
            self.calls.append((task, result))

    recorder = Recorder()
    provider = FakeProvider([_result()])
    gw = LlmGateway(
        provider=provider,
        models={
            Tier.SMALL: "small-model",
            Tier.MEDIUM: "medium-model",
            Tier.LARGE: "large-model",
            Tier.FALLBACK: "fallback-model",
        },
        retry_backoff=0.0,
        observer=recorder,
    )
    await gw.chat(task="intent", messages=[])
    assert len(recorder.calls) == 1
    assert recorder.calls[0][0] == "intent"
    assert recorder.calls[0][1].status == "ok"


async def test_observer_receives_error_after_exhausted_retries() -> None:
    from app.llm.gateway import CallObserver

    class Recorder(CallObserver):
        def __init__(self) -> None:
            self.calls: list = []

        def on_call(self, task, result):
            self.calls.append((task, result))

    recorder = Recorder()
    provider = FakeProvider([ProviderError("a"), ProviderError("b"), ProviderError("c")])
    gw = LlmGateway(
        provider=provider,
        models={
            Tier.SMALL: "small-model",
            Tier.MEDIUM: "medium-model",
            Tier.LARGE: "large-model",
            Tier.FALLBACK: "fallback-model",
        },
        retry_backoff=0.0,
        observer=recorder,
    )
    with pytest.raises(ProviderError):
        await gw.chat(task="rag_answer", messages=[])
    assert recorder.calls and recorder.calls[-1][1].status == "error"


async def test_observer_failure_does_not_break_call() -> None:
    from app.llm.gateway import CallObserver

    class Broken(CallObserver):
        def on_call(self, task, result):
            raise RuntimeError("db down")

    provider = FakeProvider([_result("ok")])
    gw = LlmGateway(
        provider=provider,
        models={
            Tier.SMALL: "small-model",
            Tier.MEDIUM: "medium-model",
            Tier.LARGE: "large-model",
            Tier.FALLBACK: "fallback-model",
        },
        retry_backoff=0.0,
        observer=Broken(),
    )
    result = await gw.chat(task="intent", messages=[])
    assert result.text == "ok"
