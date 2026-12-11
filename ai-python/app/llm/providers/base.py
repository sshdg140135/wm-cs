"""LLM 供应商抽象（T2.1）：网关只依赖本接口，OpenAI 为默认实现，测试用假实现。"""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any


class ProviderError(RuntimeError):
    """供应商调用失败（网络/限流/5xx/解析失败）；网关据此重试与降级。"""


@dataclass
class ChatResult:
    text: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0
    # 网关补充：主模型全失败后走了降级模型
    fallback_used: bool = False
    status: str = "ok"
    error_code: str | None = None


@dataclass
class StreamChunk:
    delta: str = ""
    done: bool = False
    result: ChatResult | None = None


class ChatProvider:
    """最小合约：一次 chat 完成（非流式）。流式由网关在 provider 之上组合。"""

    async def chat(
        self, model: str, messages: list[dict[str, Any]], **kwargs: Any
    ) -> ChatResult:  # pragma: no cover - 接口
        raise NotImplementedError

    async def stream_chat(
        self, model: str, messages: list[dict[str, Any]], **kwargs: Any
    ) -> AsyncIterator[StreamChunk]:  # pragma: no cover - 接口
        raise NotImplementedError
        yield  # type: ignore[unreachable]
