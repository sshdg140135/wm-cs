"""Redis 缓存包装（M2-T2.3 等）：get/set 接口与故障容错由调用方兜底。"""

from __future__ import annotations

import logging

import redis

log = logging.getLogger("app.cache")


class RedisCache:
    def __init__(self, url: str) -> None:
        self._client = redis.Redis.from_url(url, decode_responses=True, socket_timeout=2)

    def get(self, key: str) -> str | None:
        return self._client.get(key)

    def set(self, key: str, value: str, ttl: int) -> None:
        self._client.set(key, value, ex=ttl)

    def close(self) -> None:
        self._client.close()
