"""翻译任务（M2-T2.3，方案 §8.4 / design.md §7.4）。

- 统一走 LLM 网关 `task="translate"`（默认 small 档）；
- 固定文案缓存：key = sha256(text + target_locale)，Redis TTL 7d；
- 缓存不可用（Redis 故障）时降级为直接调用，不阻断链路。
"""

from __future__ import annotations

import hashlib
import logging
from typing import Protocol

from app.graph.nodes.lang import display_name
from app.llm.gateway import LlmGateway

log = logging.getLogger("app.translate")

DEFAULT_TTL_SECONDS = 7 * 24 * 3600

_SYSTEM_PROMPT = (
    "You are a professional translator for a cross-border logistics customer service."
    " Translate the user text into {language}. Preserve numbers, tracking IDs, names and"
    " formatting exactly. Output only the translation, no explanations."
)


class CacheLike(Protocol):
    def get(self, key: str) -> str | None: ...

    def set(self, key: str, value: str, ttl: int) -> None: ...


class TranslationService:
    def __init__(
        self, gateway: LlmGateway, cache: CacheLike | None, ttl_seconds: int = DEFAULT_TTL_SECONDS
    ) -> None:
        self._gateway = gateway
        self._cache = cache
        self._ttl = ttl_seconds

    async def translate(
        self, text: str, target_locale: str, source_locale: str | None = None
    ) -> str:
        """target/source 接受语言码（zh/en/ar…）或旧 locale（en_US）；缓存按原样作键。"""
        if not text.strip():
            return text
        key = _cache_key(text, target_locale)
        cached = self._cache_get(key)
        if cached is not None:
            return cached

        result = await self._gateway.chat(
            task="translate",
            messages=[
                {
                    "role": "system",
                    "content": _SYSTEM_PROMPT.format(
                        language=display_name(target_locale.split("_")[0].lower())
                    ),
                },
                {"role": "user", "content": text},
            ],
        )
        translated = result.text.strip()
        self._cache_set(key, translated)
        return translated

    def _cache_get(self, key: str) -> str | None:
        if self._cache is None:
            return None
        try:
            return self._cache.get(key)
        except Exception as e:
            log.warning("translate cache get failed: %s", e)
            return None

    def _cache_set(self, key: str, value: str) -> None:
        if self._cache is None:
            return
        try:
            self._cache.set(key, value, self._ttl)
        except Exception as e:
            log.warning("translate cache set failed: %s", e)


def _cache_key(text: str, target_locale: str) -> str:
    return hashlib.sha256((text + target_locale).encode()).hexdigest()
