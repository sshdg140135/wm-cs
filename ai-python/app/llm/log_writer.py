"""llm_call_log 写入（M2-T2.2，方案 §2.1-3：Python 直写 MySQL，本表 AI 侧独占写）。

fire-and-forget：写日志失败只告警，绝不打断用户链路。
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import Any, Protocol

from sqlalchemy import text

from app.llm.cost import estimate_cost_usd

log = logging.getLogger("app.llm.log_writer")

_INSERT_SQL = text(
    "INSERT INTO llm_call_log (trace_id, conversation_id, site_id, task, provider, model,"
    " prompt_version, input_tokens, output_tokens, cost_usd, latency_ms, status, error_code)"
    " VALUES (:trace_id, :conversation_id, 0, :task, :provider, :model, :prompt_version,"
    " :input_tokens, :output_tokens, :cost_usd, :latency_ms, :status, :error_code)"
)


@dataclass
class LlmCallLog:
    trace_id: str
    conversation_id: int | None
    task: str
    provider: str
    model: str
    prompt_version: str | None
    input_tokens: int
    output_tokens: int
    latency_ms: int
    status: str
    error_code: str | None


class _ConnLike(Protocol):
    def execute(self, stmt: Any, params: dict | None = None) -> Any: ...


ConnFactory = Callable[[], AbstractContextManager[Any]]


class LlmCallLogWriter:
    def __init__(self, conn_factory: ConnFactory) -> None:
        self._conn_factory = conn_factory

    def write(self, entry: LlmCallLog) -> None:
        params = {
            "trace_id": entry.trace_id,
            "conversation_id": entry.conversation_id,
            "task": entry.task,
            "provider": entry.provider,
            "model": entry.model,
            "prompt_version": entry.prompt_version,
            "input_tokens": entry.input_tokens,
            "output_tokens": entry.output_tokens,
            "cost_usd": estimate_cost_usd(entry.model, entry.input_tokens, entry.output_tokens),
            "latency_ms": entry.latency_ms,
            "status": entry.status,
            "error_code": entry.error_code,
        }
        try:
            with self._conn_factory() as conn:
                conn.execute(_INSERT_SQL, params)
                commit = getattr(conn, "commit", None)
                if commit is not None:
                    commit()
        except Exception as e:
            log.warning("llm_call_log write failed: %s", e)
