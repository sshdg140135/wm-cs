"""T4.3 验收：查询向量缓存（进程内 LRU + Redis + single-flight）。"""

import json

from app.embedding.cache import CachingEmbedding


class FakeEmbedding:
    _model = "m1"
    _dims = 3

    def __init__(self) -> None:
        self.query_calls: list[str] = []
        self.document_calls: int = 0

    def embed_query(self, text: str) -> list[float]:
        self.query_calls.append(text)
        return [float(len(text)), 0.0, 1.0]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        self.document_calls += 1
        return [[1.0, 2.0, 3.0] for _ in texts]


class FakeRedis:
    def __init__(self) -> None:
        self.store: dict[str, str] = {}

    def get(self, key: str) -> str | None:
        return self.store.get(key)

    def set(self, key: str, value: str, ttl: int) -> None:
        self.store[key] = value


class BrokenRedis:
    def get(self, key: str) -> str | None:
        raise RuntimeError("redis down")

    def set(self, key: str, value: str, ttl: int) -> None:
        raise RuntimeError("redis down")


def test_same_text_uses_local_cache() -> None:
    inner = FakeEmbedding()
    emb = CachingEmbedding(inner)
    a = emb.embed_query("hello")
    b = emb.embed_query("hello")
    assert a == b
    assert inner.query_calls == ["hello"]  # 只调了一次远端


def test_cache_is_shared_via_redis_across_instances() -> None:
    redis = FakeRedis()
    inner1, inner2 = FakeEmbedding(), FakeEmbedding()
    emb1 = CachingEmbedding(inner1, cache=redis)
    emb2 = CachingEmbedding(inner2, cache=redis)
    emb1.embed_query("shared text")
    emb2.embed_query("shared text")
    assert inner1.query_calls == ["shared text"]
    assert inner2.query_calls == []  # 命中 Redis，不再调远端
    # 值以 JSON 存储
    assert any(json.loads(v) == [11.0, 0.0, 1.0] for v in redis.store.values())


def test_redis_failure_falls_back_to_direct_call() -> None:
    inner = FakeEmbedding()
    emb = CachingEmbedding(inner, cache=BrokenRedis())
    assert emb.embed_query("x") == [1.0, 0.0, 1.0]
    assert emb.embed_query("x") == [1.0, 0.0, 1.0]
    assert inner.query_calls == ["x"]  # 本地缓存仍生效


def test_documents_bypass_cache_and_attributes_proxy() -> None:
    inner = FakeEmbedding()
    emb = CachingEmbedding(inner)
    assert emb.embed_documents(["a", "b"]) == [[1.0, 2.0, 3.0], [1.0, 2.0, 3.0]]
    assert inner.document_calls == 1
    assert emb._model == "m1"  # 透传给内部客户端


def test_different_texts_do_not_collide() -> None:
    inner = FakeEmbedding()
    emb = CachingEmbedding(inner)
    a = emb.embed_query("ab")
    b = emb.embed_query("abcd")
    assert a != b
    assert inner.query_calls == ["ab", "abcd"]
