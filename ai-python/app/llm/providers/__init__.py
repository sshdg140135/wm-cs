"""供应商实现（默认 OpenAI 兼容接口）。"""

from app.llm.providers.base import ChatProvider, ChatResult, ProviderError, StreamChunk

__all__ = ["ChatProvider", "ChatResult", "ProviderError", "StreamChunk"]
