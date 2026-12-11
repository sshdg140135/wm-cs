"""OpenAI 供应商（T2.1）：chat / 流式（可选 tools），错误统一转 ProviderError。

兼容任意 OpenAI 兼容端点（OPENAI_BASE_URL 指向自建网关或代理）。
"""

from __future__ import annotations

import logging
import time
from collections.abc import AsyncIterator
from typing import Any

from openai import APIConnectionError, APIStatusError, AsyncOpenAI, RateLimitError

from app.llm.providers.base import ChatProvider, ChatResult, ProviderError, StreamChunk

log = logging.getLogger("app.llm.openai")


class OpenAiProvider(ChatProvider):
    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.openai.com/v1",
        timeout: float = 60.0,
        client: AsyncOpenAI | None = None,
    ) -> None:
        self._client = client or AsyncOpenAI(api_key=api_key, base_url=base_url, timeout=timeout)

    async def chat(self, model: str, messages: list[dict[str, Any]], **kwargs: Any) -> ChatResult:
        started = time.monotonic()
        try:
            resp = await self._client.chat.completions.create(
                model=model, messages=messages, **kwargs
            )
        except (APIConnectionError, RateLimitError, APIStatusError) as e:
            raise ProviderError(f"openai chat failed: {e}") from e
        if not resp.choices:
            raise ProviderError("openai returned no choices")
        usage = resp.usage
        return ChatResult(
            text=resp.choices[0].message.content or "",
            model=resp.model or model,
            input_tokens=usage.prompt_tokens if usage else 0,
            output_tokens=usage.completion_tokens if usage else 0,
            latency_ms=int((time.monotonic() - started) * 1000),
        )

    async def stream_chat(
        self, model: str, messages: list[dict[str, Any]], **kwargs: Any
    ) -> AsyncIterator[StreamChunk]:
        started = time.monotonic()
        try:
            stream = await self._client.chat.completions.create(
                model=model,
                messages=messages,
                stream=True,
                stream_options={"include_usage": True},
                **kwargs,
            )
        except (APIConnectionError, RateLimitError, APIStatusError) as e:
            raise ProviderError(f"openai stream failed: {e}") from e

        text_parts: list[str] = []
        input_tokens = 0
        output_tokens = 0
        async for event in stream:
            if event.usage is not None:
                input_tokens = event.usage.prompt_tokens or input_tokens
                output_tokens = event.usage.completion_tokens or output_tokens
            if not event.choices:
                continue
            delta = event.choices[0].delta.content or ""
            if delta:
                text_parts.append(delta)
                yield StreamChunk(delta=delta)
        yield StreamChunk(
            done=True,
            result=ChatResult(
                text="".join(text_parts),
                model=model,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                latency_ms=int((time.monotonic() - started) * 1000),
            ),
        )
