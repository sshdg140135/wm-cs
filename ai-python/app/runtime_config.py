"""bot 版本运行时配置缓存（M2-T2.15）：Python 侧 TTL 5min，Java 为唯一事实源。

- 命中未过期缓存 → 直接返回；
- 拉取失败 → 有旧值用旧值（stale-if-error），否则空 dict（调用方按默认阈值降级）。
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Any, Protocol

log = logging.getLogger("app.runtime_config")

DEFAULT_TTL_SECONDS = 300  # 5min：配置变更最迟 5min 生效（T2.15 验收）


class RuntimeConfigClientLike(Protocol):
    async def fetch(self, bot_version_id: int, locale: str) -> dict[str, Any]: ...


class RuntimeConfigCache:
    def __init__(
        self,
        client: RuntimeConfigClientLike,
        ttl_seconds: int = DEFAULT_TTL_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._client = client
        self._ttl = ttl_seconds
        self._clock = clock
        self._entries: dict[tuple[int, str], tuple[float, dict[str, Any]]] = {}

    async def get(self, bot_version_id: int, locale: str) -> dict[str, Any]:
        key = (bot_version_id, locale)
        now = self._clock()
        entry = self._entries.get(key)
        if entry is not None and entry[0] > now:
            return entry[1]
        try:
            value = await self._client.fetch(bot_version_id, locale)
        except Exception as e:
            log.warning("runtime config fetch failed for %s: %s", key, e)
            return entry[1] if entry is not None else {}
        self._entries[key] = (now + self._ttl, value)
        return value

    def invalidate(self, bot_version_id: int | None = None) -> None:
        if bot_version_id is None:
            self._entries.clear()
        else:
            for key in [k for k in self._entries if k[0] == bot_version_id]:
                del self._entries[key]
