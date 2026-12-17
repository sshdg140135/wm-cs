"""T2.3 验收：翻译任务走 LLM 网关，译文按 sha256(text+locale) 缓存 Redis，TTL 7d。"""

import hashlib

from app.llm.cost import MODEL_PRICE  # noqa: F401 - 确保模块可导入
from app.translate.service import TranslationService


class FakeCache:
    def __init__(self) -> None:
        self.data: dict[str, str] = {}
        self.ttls: dict[str, int] = {}

    def get(self, key: str) -> str | None:
        return self.data.get(key)

    def set(self, key: str, value: str, ttl: int) -> None:
        self.data[key] = value
        self.ttls[key] = ttl


class FakeGateway:
    def __init__(self, outputs: list[str]) -> None:
        self.outputs = list(outputs)
        self.calls: list[tuple[str, list[dict]]] = []

    async def chat(self, task: str, messages: list[dict], **kwargs):
        self.calls.append((task, messages))
        from app.llm.providers.base import ChatResult

        return ChatResult(
            text=self.outputs.pop(0), model="small-model", input_tokens=10, output_tokens=5
        )


def _service(gateway: FakeGateway, cache: FakeCache) -> TranslationService:
    return TranslationService(gateway=gateway, cache=cache, ttl_seconds=7 * 24 * 3600)


async def test_translate_calls_llm_and_caches_by_text_and_locale() -> None:
    gw = FakeGateway(["مرحبا"])
    cache = FakeCache()
    svc = _service(gw, cache)

    out = await svc.translate("Hello", target_locale="ar_SA", source_locale="en_US")
    assert out == "مرحبا"
    assert gw.calls[0][0] == "translate"
    key = hashlib.sha256(("Hello" + "ar_SA").encode()).hexdigest()
    assert cache.data[key] == "مرحبا"
    assert cache.ttls[key] == 7 * 24 * 3600


async def test_second_translation_hits_cache_without_llm_call() -> None:
    gw = FakeGateway(["مرحبا"])
    cache = FakeCache()
    svc = _service(gw, cache)

    await svc.translate("Hello", target_locale="ar_SA")
    out = await svc.translate("Hello", target_locale="ar_SA")
    assert out == "مرحبا"
    assert len(gw.calls) == 1


async def test_different_locale_is_different_cache_key() -> None:
    gw = FakeGateway(["one", "two"])
    cache = FakeCache()
    svc = _service(gw, cache)
    await svc.translate("Hi", target_locale="ar_SA")
    await svc.translate("Hi", target_locale="en_US")
    assert len(gw.calls) == 2
    assert len(cache.data) == 2


async def test_cache_failure_degrades_to_direct_call() -> None:
    class BrokenCache(FakeCache):
        def get(self, key: str) -> str | None:
            raise RuntimeError("redis down")

        def set(self, key: str, value: str, ttl: int) -> None:
            raise RuntimeError("redis down")

    gw = FakeGateway(["ok"])
    svc = _service(gw, BrokenCache())
    out = await svc.translate("Hi", target_locale="ar_SA")
    assert out == "ok"
    assert len(gw.calls) == 1


async def test_prompt_includes_target_locale_and_text() -> None:
    gw = FakeGateway(["x"])
    svc = _service(gw, FakeCache())
    await svc.translate("Delivered", target_locale="ar_SA")
    system_or_user = str(gw.calls[0][1])
    assert "Arabic" in system_or_user
    assert "Delivered" in system_or_user
