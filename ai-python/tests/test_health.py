from typing import Any

from fastapi.testclient import TestClient

from app.main import app


def test_healthz() -> None:
    client = TestClient(app)
    resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_readyz() -> None:
    client = TestClient(app)
    assert client.get("/readyz").json() == {"status": "ready"}


def test_trace_id_generated() -> None:
    client = TestClient(app)
    resp = client.get("/healthz")
    trace = resp.headers.get("x-trace-id", "")
    assert len(trace) == 32 and all(c in "0123456789abcdef" for c in trace)


def test_traceparent_propagated() -> None:
    client = TestClient(app)
    tp = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
    resp = client.get("/healthz", headers={"traceparent": tp})
    assert resp.headers["x-trace-id"] == "4bf92f3577b34da6a3ce929d0e0e4736"


def test_json_log_line(caplog: Any) -> None:
    from app.logging_setup import JsonFormatter, trace_id_var

    fmt = JsonFormatter()
    record = __import__("logging").LogRecord("x", 20, "p", 1, "hello", None, None)
    token = trace_id_var.set("abc123")
    try:
        line = fmt.format(record)
    finally:
        trace_id_var.reset(token)
    assert '"trace_id": "abc123"' in line
    assert '"msg": "hello"' in line
