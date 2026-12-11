"""T2.2 观测适配验收：contextvar 上下文 → llm_call_log 行。"""

from app.llm.log_writer import LlmCallLog
from app.llm.observer import LogWritingObserver, bind_llm_context
from app.llm.providers.base import ChatResult


class RecordingWriter:
    def __init__(self) -> None:
        self.entries: list[LlmCallLog] = []

    def write(self, entry: LlmCallLog) -> None:
        self.entries.append(entry)


def _result(**over) -> ChatResult:
    base = {
        "text": "hi",
        "model": "gpt-4.1-mini",
        "input_tokens": 100,
        "output_tokens": 40,
        "latency_ms": 320,
        "status": "ok",
    }
    base.update(over)
    return ChatResult(**base)


def test_observer_writes_entry_with_bound_context() -> None:
    writer = RecordingWriter()
    observer = LogWritingObserver(writer=writer)
    bind_llm_context("t" * 32, "42")
    observer.on_call("intent", _result())

    assert len(writer.entries) == 1
    entry = writer.entries[0]
    assert entry.trace_id == "t" * 32
    assert entry.conversation_id == 42
    assert entry.task == "intent"
    assert entry.model == "gpt-4.1-mini"


def test_observer_skips_without_context() -> None:
    writer = RecordingWriter()
    observer = LogWritingObserver(writer=writer)
    bind_llm_context("")  # 清空上下文（模拟无请求的后台任务）
    observer.on_call("intent", _result())
    assert writer.entries == []


def test_observer_marks_fallback_status() -> None:
    writer = RecordingWriter()
    observer = LogWritingObserver(writer=writer)
    bind_llm_context("a" * 32)
    observer.on_call("rag_answer", _result(status="fallback", fallback_used=True))
    assert writer.entries[0].status == "fallback"
