"""网关观测适配（M2-T2.2）：ChatResult → llm_call_log。

网关是进程级共享的，trace_id / conversation_id 是每请求的：用 contextvar 传上下文，
由 respond 路由在流开始时 set，节点内的所有 LLM 调用自动带上同一 trace。
"""

from __future__ import annotations

from contextvars import ContextVar

from app.llm.gateway import CallObserver
from app.llm.log_writer import LlmCallLog, LlmCallLogWriter
from app.llm.providers.base import ChatResult

_trace_id: ContextVar[str] = ContextVar("llm_trace_id", default="")
_conversation_id: ContextVar[str | None] = ContextVar("llm_conversation_id", default=None)


def bind_llm_context(trace_id: str, conversation_id: str | None = None) -> None:
    _trace_id.set(trace_id)
    _conversation_id.set(conversation_id)


class LogWritingObserver(CallObserver):
    def __init__(
        self,
        writer: LlmCallLogWriter,
        provider: str = "openai",
        prompt_version: str | None = None,
    ) -> None:
        self._writer = writer
        self._provider = provider
        self._prompt_version = prompt_version

    def on_call(self, task: str, result: ChatResult) -> None:
        trace_id = _trace_id.get()
        if not trace_id:
            return  # 非请求上下文（如后台任务）不落库
        conversation_id: int | None = None
        raw_conversation = _conversation_id.get()
        if raw_conversation is not None:
            try:
                conversation_id = int(raw_conversation)
            except (TypeError, ValueError):
                conversation_id = None
        self._writer.write(
            LlmCallLog(
                trace_id=trace_id[:32],
                conversation_id=conversation_id,
                task=task,
                provider=self._provider,
                model=result.model or "unknown",
                prompt_version=self._prompt_version,
                input_tokens=result.input_tokens,
                output_tokens=result.output_tokens,
                latency_ms=result.latency_ms,
                status=result.status,
                error_code=result.error_code,
            )
        )
