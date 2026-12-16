"""阿里云 text-embedding-v4 客户端（M1-T1.8；OpenAI 兼容协议）。

协议（用户决策 2026-12-16）：所有环境统一走 OpenAI 兼容端点 `POST {base}/embeddings`，
请求 `{model, input: [text], dimensions}`，响应 `data[{index, embedding}]`。
本机/公司网关（token.imile.com/v1）与 DashScope compat 模式均支持该形态。

要点（方案 §6 / design.md §7.2）：
- 批量 ≤10 条/请求（DashScope 限制），超出自动分片；
- 5xx / 网络错误指数退避重试，默认 2 次；
- 返回维度必须与索引 mapping 的 dims 一致，不一致直接失败（维度变更需全量重建索引）。
"""

from __future__ import annotations

import logging
import time

import httpx

log = logging.getLogger("app.embedding")

_BATCH_SIZE = 10


class AliyunEmbeddingClient:
    def __init__(
        self,
        api_key: str,
        base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1",
        model: str = "text-embedding-v4",
        dims: int = 1024,
        client: httpx.Client | None = None,
        max_retries: int = 2,
        backoff_base: float = 0.5,
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._dims = dims
        self._client = client or httpx.Client(timeout=30.0)
        self._max_retries = max_retries
        self._backoff_base = backoff_base

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        out: list[list[float]] = []
        for start in range(0, len(texts), _BATCH_SIZE):
            out.extend(self._embed_batch(texts[start : start + _BATCH_SIZE]))
        return out

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]

    def _embed_batch(self, texts: list[str]) -> list[list[float]]:
        last_error: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                resp = self._client.post(
                    f"{self._base_url}/embeddings",
                    headers={
                        "Authorization": f"Bearer {self._api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": self._model,
                        "input": texts,
                        "dimensions": self._dims,
                    },
                )
                if resp.status_code >= 500:
                    raise RuntimeError(f"embedding upstream {resp.status_code}: {resp.text[:200]}")
                resp.raise_for_status()
                body = resp.json()
                items = sorted(body["data"], key=lambda e: e.get("index", 0))
                vectors = [e["embedding"] for e in items]
                for v in vectors:
                    if len(v) != self._dims:
                        raise RuntimeError(
                            f"embedding dimension mismatch: got {len(v)}, expected {self._dims}"
                        )
                return vectors
            except Exception as exc:
                last_error = exc
                if attempt < self._max_retries:
                    sleep = self._backoff_base * (2**attempt)
                    log.warning(
                        "embedding attempt %d failed: %s, retry in %.2fs", attempt + 1, exc, sleep
                    )
                    if sleep > 0:
                        time.sleep(sleep)
        raise RuntimeError(f"embedding failed after {self._max_retries + 1} attempts: {last_error}")
