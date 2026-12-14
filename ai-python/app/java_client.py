"""Java 内部接口客户端（M2-T2.13/T2.15）：工具调用与 bot 运行时配置。

统一 HTTP/1.1、X-Internal-Token 鉴权（方案 §4 内部鉴权）。
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

log = logging.getLogger("app.java_client")


class JavaToolClient:
    def __init__(
        self,
        base_url: str,
        internal_token: str,
        client: httpx.AsyncClient | None = None,
        timeout: float = 5.0,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._token = internal_token
        self._client = client or httpx.AsyncClient(timeout=timeout)

    async def invoke(
        self, tool_code: str, params: dict[str, Any], trace_id: str | None = None
    ) -> dict[str, Any]:
        headers = {"X-Internal-Token": self._token}
        if trace_id:
            headers["X-Trace-Id"] = trace_id
        resp = await self._client.post(
            f"{self._base_url}/internal/tools/{tool_code}:invoke",
            json={"params": params},
            headers=headers,
        )
        resp.raise_for_status()
        body = resp.json()
        if not body.get("ok", False):
            raise RuntimeError(f"tool {tool_code} failed: {body.get('errorCode')}")
        return body["data"]


class JavaRuntimeConfigClient:
    def __init__(
        self,
        base_url: str,
        internal_token: str,
        client: httpx.AsyncClient | None = None,
        timeout: float = 5.0,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._token = internal_token
        self._client = client or httpx.AsyncClient(timeout=timeout)

    async def fetch(self, bot_version_id: int, locale: str) -> dict[str, Any]:
        resp = await self._client.get(
            f"{self._base_url}/internal/bots/versions/{bot_version_id}/runtime-config",
            params={"locale": locale},
            headers={"X-Internal-Token": self._token},
        )
        resp.raise_for_status()
        return resp.json()


class JavaAiConfigClient:
    """AI 依赖配置（M3-T3.11）：GET /internal/ai/config → {config: {...}, fingerprint}。"""

    def __init__(
        self,
        base_url: str,
        internal_token: str,
        client: httpx.AsyncClient | None = None,
        timeout: float = 5.0,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._token = internal_token
        self._client = client or httpx.AsyncClient(timeout=timeout)

    async def fetch(self) -> dict[str, Any]:
        resp = await self._client.get(
            f"{self._base_url}/internal/ai/config",
            headers={"X-Internal-Token": self._token},
        )
        resp.raise_for_status()
        body = resp.json()
        config = body.get("config") or {}
        config["fingerprint"] = body.get("fingerprint") or ""
        return config
