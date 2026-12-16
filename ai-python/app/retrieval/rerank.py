"""检索重排（M2-T2.5，design.md §7.2 / §6.8）：阿里云 qwen3.7-text-rerank。

协议（用户决策 2026-12-16）：所有环境统一走 OpenAI 兼容端点 `POST {base}/rerank`，
请求 `{model, query, documents, top_n}`（jina/cohere 风格），
响应 `results[{index, relevance_score}]`。

- top-20 重排取 top-6；
- 超时 / 5xx / 解析失败 → 降级为 RRF 原顺序（保证可用性优先于精度）。
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

log = logging.getLogger("app.retrieval.rerank")

RERANK_MODEL = "qwen3.7-text-rerank"


class AliyunReranker:
    def __init__(
        self,
        api_key: str,
        base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1",
        model: str = RERANK_MODEL,
        client: httpx.Client | None = None,
        timeout: float = 2.0,
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._client = client or httpx.Client(timeout=timeout)
        self._timeout = timeout

    def rerank(self, query: str, chunks: list[dict], top_n: int) -> list[dict]:
        if not chunks:
            return []
        documents = [c.get("content") or c.get("text") or "" for c in chunks]
        resp = self._client.post(
            f"{self._base_url}/rerank",
            headers={"Authorization": f"Bearer {self._api_key}"},
            json={
                "model": self._model,
                "query": query,
                "documents": documents,
                "top_n": top_n,
            },
            timeout=self._timeout,
        )
        if resp.status_code >= 500:
            raise RuntimeError(f"rerank upstream {resp.status_code}")
        resp.raise_for_status()
        results = resp.json()["results"]
        out = []
        for r in results[:top_n]:
            chunk = dict(chunks[r["index"]])
            chunk["rerank_score"] = float(r["relevance_score"])
            out.append(chunk)
        return out


def rerank_or_passthrough(ranker: Any, query: str, chunks: list[dict], top_n: int) -> list[dict]:
    """重排失败（超时/5xx/解析异常）时按原 RRF 顺序截断，保证主链路不中断。"""
    if not chunks:
        return []
    try:
        return ranker.rerank(query=query, chunks=chunks, top_n=top_n)
    except Exception as e:
        log.warning("rerank failed, falling back to RRF order: %s", e)
        return chunks[:top_n]
