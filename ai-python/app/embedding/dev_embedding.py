"""开发用确定性向量客户端（M1-T1.9 联调用）。

仅当 ``EMBEDDING_PROVIDER=dev`` 时启用：对文本做 sha256 派生 1024 维伪向量，维度与生产一致、
同文本同向量，便于本地/CI 在无 DashScope key 的情况下验证「发布 → 摄取 → ES 可检索」链路。
**生产必须使用默认的 dashscope provider。**
"""

from __future__ import annotations

import hashlib
import math


class DevEmbeddingClient:
    def __init__(self, dims: int = 1024) -> None:
        self._dims = dims

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vector(text)

    def _vector(self, text: str) -> list[float]:
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        raw = [digest[i % len(digest)] - 128 for i in range(self._dims)]
        norm = math.sqrt(sum(x * x for x in raw)) or 1.0
        return [x / norm for x in raw]
