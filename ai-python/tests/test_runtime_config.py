"""T2.15 验收：runtime-config 缓存 TTL 5min——配置变更 5min 内生效。"""

from app.runtime_config import RuntimeConfigCache


class FakeClient:
    def __init__(self, values: list[dict | Exception]) -> None:
        self.values = list(values)
        self.calls: list[tuple[int, str]] = []

    async def fetch(self, bot_version_id: int, locale: str) -> dict:
        self.calls.append((bot_version_id, locale))
        value = self.values.pop(0)
        if isinstance(value, Exception):
            raise value
        return value


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


async def test_cache_hits_within_ttl() -> None:
    client = FakeClient([{"thresholds": {"groundedness_min": 0.7}}])
    clock = FakeClock()
    cache = RuntimeConfigCache(client, ttl_seconds=300, clock=clock)

    first = await cache.get(1, "en_US")
    clock.now += 299
    second = await cache.get(1, "en_US")
    assert first == second
    assert len(client.calls) == 1


async def test_refetches_after_ttl() -> None:
    client = FakeClient([{"v": 1}, {"v": 2}])
    clock = FakeClock()
    cache = RuntimeConfigCache(client, ttl_seconds=300, clock=clock)

    assert (await cache.get(1, "en_US"))["v"] == 1
    clock.now += 301
    assert (await cache.get(1, "en_US"))["v"] == 2
    assert len(client.calls) == 2


async def test_locale_is_part_of_key() -> None:
    client = FakeClient([{"locale": "en_US"}, {"locale": "ar_SA"}])
    cache = RuntimeConfigCache(client, ttl_seconds=300, clock=FakeClock())
    assert (await cache.get(1, "en_US"))["locale"] == "en_US"
    assert (await cache.get(1, "ar_SA"))["locale"] == "ar_SA"
    assert len(client.calls) == 2


async def test_fetch_failure_returns_empty_without_cache() -> None:
    client = FakeClient([RuntimeError("java down")])
    cache = RuntimeConfigCache(client, ttl_seconds=300, clock=FakeClock())
    assert await cache.get(9, "en_US") == {}


async def test_fetch_failure_falls_back_to_stale_value() -> None:
    client = FakeClient([{"v": 1}, RuntimeError("java down")])
    clock = FakeClock()
    cache = RuntimeConfigCache(client, ttl_seconds=300, clock=clock)
    await cache.get(1, "en_US")
    clock.now += 400  # 已过期
    assert (await cache.get(1, "en_US"))["v"] == 1


async def test_invalidate_forces_refetch() -> None:
    client = FakeClient([{"v": 1}, {"v": 2}])
    cache = RuntimeConfigCache(client, ttl_seconds=300, clock=FakeClock())
    await cache.get(1, "en_US")
    cache.invalidate(1)
    assert (await cache.get(1, "en_US"))["v"] == 2
