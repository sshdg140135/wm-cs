"""trace_id 中间件：沿用上游 X-Trace-Id / traceparent，缺省生成，并回写响应头。"""

import re
import uuid
from collections.abc import Awaitable, Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.logging_setup import trace_id_var

_TRACE_RE = re.compile(r"^[0-9a-f]{32}$")
_TRACEPARENT_RE = re.compile(r"^[0-9a-f]{2}-([0-9a-f]{32})-[0-9a-f]{16}-[0-9a-f]{2}$")


def _resolve_trace_id(request: Request) -> str:
    tp = request.headers.get("traceparent")
    if tp:
        m = _TRACEPARENT_RE.match(tp.strip())
        if m:
            return m.group(1)
    header = request.headers.get("x-trace-id", "")
    if _TRACE_RE.match(header):
        return header
    return uuid.uuid4().hex


class TraceIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        trace_id = _resolve_trace_id(request)
        token = trace_id_var.set(trace_id)
        try:
            response = await call_next(request)
        finally:
            trace_id_var.reset(token)
        response.headers["X-Trace-Id"] = trace_id
        return response
