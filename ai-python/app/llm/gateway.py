"""LLM 统一网关（M2-T2.1，方案 §8.4 / design.md §6.6）。

职责：
- 按 task 选档位（small / medium / large），档位映射到具体模型（可用配置覆盖）；
- 失败重试 1 次（指数退避），仍失败切换降级模型（fallback 档）；
- 每次调用产出一份 :class:`ChatResult`（tokens / 时延 / 是否降级），
  由上方调用方落 llm_call_log（T2.2）。

刻意不做的事：限流、预算熔断（一期只记录成本）。
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import AsyncIterator
from enum import StrEnum
from typing import Any

from app.llm.providers.base import ChatProvider, ChatResult, ProviderError, StreamChunk

log = logging.getLogger("app.llm.gateway")


class CallObserver:
    """调用完成回调（T2.2 落地 llm_call_log）：由装配层注入，网关不依赖存储实现。"""

    def on_call(self, task: str, result: ChatResult) -> None:  # pragma: no cover - 接口
        pass


class Tier(StrEnum):
    SMALL = "small"
    MEDIUM = "medium"
    LARGE = "large"
    FALLBACK = "fallback"


# 任务 → 默认档位（design.md §6.8 路由表；可被 bot_version.model_policy 覆盖，T2.15）
TASK_TIER: dict[str, Tier] = {
    "intent": Tier.SMALL,
    "guard": Tier.SMALL,
    "language": Tier.SMALL,
    "faq_match": Tier.SMALL,
    "translate": Tier.SMALL,
    "handoff_summary": Tier.MEDIUM,
    "assist_draft": Tier.MEDIUM,
    "rag_answer": Tier.LARGE,
    "tool_answer": Tier.LARGE,
    "smalltalk": Tier.SMALL,
    "groundedness": Tier.SMALL,
}


class LlmGateway:
    def __init__(
        self,
        provider: ChatProvider,
        models: dict[Tier, str],
        task_tier: dict[str, Tier] | None = None,
        retry_backoff: float = 0.5,
        observer: CallObserver | None = None,
    ) -> None:
        self._provider = provider
        self._models = models
        self._task_tier = {**TASK_TIER, **(task_tier or {})}
        self._retry_backoff = retry_backoff
        self._observer = observer

    def _notify(self, task: str, result: ChatResult) -> ChatResult:
        if self._observer is not None:
            try:
                self._observer.on_call(task, result)
            except Exception as e:
                log.warning("llm observer failed: %s", e)
        return result

    def tier_for(self, task: str) -> Tier:
        return self._task_tier.get(task, Tier.SMALL)

    def model_for(self, task: str, override_tier: Tier | None = None) -> str:
        return self._models[override_tier or self.tier_for(task)]

    async def chat(
        self,
        task: str,
        messages: list[dict[str, Any]],
        override_tier: Tier | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        tier = override_tier or self.tier_for(task)
        model = self._models[tier]
        started = time.monotonic()

        for attempt in range(2):  # 主模型：首次 + 重试 1 次
            try:
                result = await self._provider.chat(model, messages, **kwargs)
                result.model = model
                result.latency_ms = int((time.monotonic() - started) * 1000)
                return self._notify(task, result)
            except ProviderError as e:
                if attempt == 0 and self._retry_backoff > 0:
                    await asyncio.sleep(self._retry_backoff)
                log.warning(
                    "llm task=%s model=%s attempt=%d failed: %s", task, model, attempt + 1, e
                )

        fallback_model = self._models[Tier.FALLBACK]
        if fallback_model == model:
            self._notify(
                task,
                ChatResult(
                    text="",
                    model=model,
                    status="error",
                    latency_ms=int((time.monotonic() - started) * 1000),
                ),
            )
            raise ProviderError(f"llm task={task} failed on retry (no fallback model differs)")
        log.warning("llm task=%s switching to fallback model=%s", task, fallback_model)
        try:
            result = await self._provider.chat(fallback_model, messages, **kwargs)
        except ProviderError as e:
            self._notify(
                task,
                ChatResult(
                    text="",
                    model=fallback_model,
                    status="error",
                    latency_ms=int((time.monotonic() - started) * 1000),
                ),
            )
            raise ProviderError(f"llm task={task} failed on fallback too: {e}") from e
        result.model = fallback_model
        result.latency_ms = int((time.monotonic() - started) * 1000)
        result.fallback_used = True
        result.status = "fallback"
        return self._notify(task, result)

    async def stream(
        self,
        task: str,
        messages: list[dict[str, Any]],
        override_tier: Tier | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[StreamChunk]:
        """流式：仅在首字节前做重试/降级，一旦开始输出不再切换（避免混流）。"""
        tier = override_tier or self.tier_for(task)
        model = self._models[tier]
        started = time.monotonic()
        stream = self._provider.stream_chat(model, messages, **kwargs).__aiter__()

        try:
            first = await self._next(stream)
        except ProviderError:
            log.warning(
                "llm stream task=%s model=%s failed before first byte, retrying", task, model
            )
            retry_stream = self._provider.stream_chat(model, messages, **kwargs).__aiter__()
            try:
                first = await self._next(retry_stream)
                stream = retry_stream
            except ProviderError:
                fallback_model = self._models[Tier.FALLBACK]
                log.warning("llm stream task=%s falling back to %s", task, fallback_model)
                stream = self._provider.stream_chat(fallback_model, messages, **kwargs).__aiter__()
                first = await self._next(stream)

        last_result: ChatResult | None = None
        chunk = first
        while True:
            if chunk.done:
                last_result = chunk.result
                break
            yield chunk
            try:
                chunk = await self._next(stream)
            except StopAsyncIteration:
                break
            except ProviderError as e:
                # 流中断：以已输出内容收尾，状态标 error 交给调用方决定降级话术
                log.warning("llm stream task=%s broke mid-stream: %s", task, e)
                last_result = ChatResult(
                    text="", model=model, status="error", latency_ms=_ms(started)
                )
                break

        if last_result is not None:
            if last_result.model is None or last_result.model == "":
                last_result.model = model
            if last_result.latency_ms == 0:
                last_result.latency_ms = _ms(started)
            self._notify(task, last_result)
            yield StreamChunk(done=True, result=last_result)

    @staticmethod
    async def _next(stream: AsyncIterator[StreamChunk]) -> StreamChunk:
        try:
            return await stream.__anext__()
        except StopAsyncIteration as e:
            raise ProviderError("stream ended unexpectedly") from e


def _ms(start: float) -> int:
    return int((time.monotonic() - start) * 1000)
