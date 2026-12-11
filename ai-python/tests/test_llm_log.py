"""T2.2 验收：每次 LLM 调用产生 llm_call_log 记录，成本按 MODEL_PRICE 计算。"""

from app.llm.cost import MODEL_PRICE, estimate_cost_usd
from app.llm.log_writer import LlmCallLog, LlmCallLogWriter


class FakeConn:
    def __init__(self) -> None:
        self.rows: list[dict] = []

    def execute(self, stmt, params=None):
        self.rows.append(dict(params or {}))


def test_cost_computed_from_price_table() -> None:
    # gpt-4.1: $2 / 1M input, $8 / 1M output（价格表随官方调整）
    assert "gpt-4.1" in MODEL_PRICE
    cost = estimate_cost_usd("gpt-4.1", input_tokens=1_000_000, output_tokens=500_000)
    assert abs(cost - (2.0 + 4.0)) < 1e-9


def test_unknown_model_cost_is_zero() -> None:
    assert estimate_cost_usd("unknown-model", 1000, 1000) == 0.0


def test_log_writer_inserts_row_with_all_fields() -> None:
    conn = FakeConn()
    writer = LlmCallLogWriter(conn_factory=lambda: _Ctx(conn))
    writer.write(
        LlmCallLog(
            trace_id="t" * 32,
            conversation_id=None,
            task="rag_answer",
            provider="openai",
            model="gpt-4.1",
            prompt_version="main@1",
            input_tokens=1200,
            output_tokens=300,
            latency_ms=850,
            status="ok",
            error_code=None,
        )
    )
    assert len(conn.rows) == 1
    row = conn.rows[0]
    assert row["task"] == "rag_answer"
    assert row["model"] == "gpt-4.1"
    assert row["prompt_version"] == "main@1"
    assert row["status"] == "ok"
    assert row["trace_id"] == "t" * 32
    # gpt-4.1: 1200/1M*2 + 300/1M*8 = 0.0024 + 0.0024
    assert abs(float(row["cost_usd"]) - 0.0048) < 1e-9


def test_writer_swallows_db_errors() -> None:
    """日志失败不能打断用户链路（fire-and-forget 语义）。"""

    class BrokenConn(FakeConn):
        def execute(self, stmt, params=None):
            raise RuntimeError("db down")

    writer = LlmCallLogWriter(conn_factory=lambda: _Ctx(BrokenConn()))
    writer.write(
        LlmCallLog(
            trace_id="t" * 32,
            conversation_id=None,
            task="intent",
            provider="openai",
            model="gpt-4.1-mini",
            prompt_version=None,
            input_tokens=1,
            output_tokens=1,
            latency_ms=1,
            status="ok",
            error_code=None,
        )
    )  # 不抛异常


class _Ctx:
    def __init__(self, conn: FakeConn) -> None:
        self._conn = conn

    def __enter__(self):
        return self._conn

    def __exit__(self, *args) -> None:
        return None
