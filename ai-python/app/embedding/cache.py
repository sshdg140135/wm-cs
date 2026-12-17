"""查询向量缓存（T4.3 压测优化）：同文本不再重复调用远端 embedding。

每回合会做两次查询向量化（路由 FAQ 匹配 + RAG 检索），文本相同；500 并发下
同一问题被反复向量化，外部网关直接 429。缓存分层：
- 进程内 LRU（热路径，零开销；多 worker 各自一份）；
- Redis（跨 worker/重启；故障时静默降级为直调）；
- 每 key 锁（single-flight）：并发首轮同问题只发一次远端请求。

键 = sha256(model|dims|text)；向量 JSON 存储（1024 维 ≈ 20KB，可接受）。
embed_documents（摄取批量）不做缓存：摄取文本互不相同且一次即弃。
"""

from __future__ import annotations

import hashlib
import json
import logging
import threading
from collections import OrderedDict
from typing import Any

log = logging.getLogger("app.embedding.cache")

DEFAULT_TTL_SECONDS = 7 * 24 * 3600
DEFAULT_LOCAL_MAX = 2048


class CachingEmbedding:
    def __init__(
        self,
        inner: Any,
        cache: Any | None = None,
        ttl_seconds: int = DEFAULT_TTL_SECONDS,
        local_max: int = DEFAULT_LOCAL_MAX,
    ) -> None:
        self._inner = inner
        self._cache = cache
        self._ttl = ttl_seconds
        self._local_max = local_max
        self._local: OrderedDict[str, list[float]] = OrderedDict()
        self._local_guard = threading.Lock()
        self._locks: dict[str, threading.Lock] = {}
        self._locks_guard = threading.Lock()

    # ---------- 缓存键与本地 LRU ----------

    def _key(self, text: str) -> str:
        model = getattr(self._inner, "_model", "")
        dims = getattr(self._inner, "_dims", "")
        digest = hashlib.sha256(f"{model}|{dims}|{text}".encode()).hexdigest()
        return f"emb:q:{digest}"

    def _local_get(self, key: str) -> list[float] | None:
        with self._local_guard:
            vector = self._local.get(key)
            if vector is not None:
                self._local.move_to_end(key)
            return vector

    def _local_set(self, key: str, vector: list[float]) -> None:
        with self._local_guard:
            self._local[key] = vector
            self._local.move_to_end(key)
            while len(self._local) > self._local_max:
                self._local.popitem(last=False)

    def _key_lock(self, key: str) -> threading.Lock:
        with self._locks_guard:
            lock = self._locks.get(key)
            if lock is None:
                if len(self._locks) > self._local_max:  # 防止键空间无限增长
                    self._locks.clear()
                lock = self._locks[key] = threading.Lock()
            return lock

    # ---------- 对外接口 ----------

    def embed_query(self, text: str) -> list[float]:
        key = self._key(text)
        vector = self._local_get(key)
        if vector is not None:
            return vector
        with self._key_lock(key):
            vector = self._local_get(key)  # 等锁期间可能已被同 key 线程填充
            if vector is not None:
                return vector
            if self._cache is not None:
                try:
                    raw = self._cache.get(key)
                    if raw:
                        vector = json.loads(raw)
                        self._local_set(key, vector)
                        return vector
                except Exception as e:  # Redis 故障降级
                    log.warning("embedding cache get failed: %s", e)
            vector = self._inner.embed_query(text)
            self._local_set(key, vector)
            if self._cache is not None:
                try:
                    self._cache.set(key, json.dumps(vector), self._ttl)
                except Exception as e:
                    log.warning("embedding cache set failed: %s", e)
            return vector

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._inner.embed_documents(texts)

    def __getattr__(self, name: str) -> Any:
        # 透传其余属性（_model/_dims 等）给内部客户端
        if name.startswith("__") or name == "_inner":
            raise AttributeError(name)
        return getattr(self._inner, name)
