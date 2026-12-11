"""T1.8 验收：阿里云 text-embedding-v4 客户端——批量 ≤10、重试、维度校验。"""

import httpx
import pytest

from app.embedding.aliyun_embedding import AliyunEmbeddingClient


def _client(handler, dims: int = 1024) -> AliyunEmbeddingClient:
    transport = httpx.MockTransport(handler)
    return AliyunEmbeddingClient(
        api_key="test-key",
        base_url="https://dashscope.test",
        model="text-embedding-v4",
        dims=dims,
        client=httpx.Client(transport=transport),
        max_retries=2,
        backoff_base=0.0,
    )


def _ok(request: httpx.Request) -> httpx.Response:
    import json

    body = json.loads(request.content)
    texts = body["input"]["texts"]
    return httpx.Response(
        200,
        json={
            "output": {
                "embeddings": [
                    {"text_index": i, "embedding": [0.01] * 1024} for i in range(len(texts))
                ]
            },
            "usage": {"total_tokens": len(texts) * 10},
        },
    )


def test_batches_of_at_most_10() -> None:
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        import json

        calls.append(len(json.loads(request.content)["input"]["texts"]))
        return _ok(request)

    client = _client(handler)
    vectors = client.embed_documents([f"t{i}" for i in range(23)])
    assert len(vectors) == 23
    assert max(calls) <= 10
    assert len(calls) == 3  # 10 + 10 + 3


def test_retries_on_5xx_then_succeeds() -> None:
    attempts = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        attempts["n"] += 1
        if attempts["n"] == 1:
            return httpx.Response(500, json={"message": "busy"})
        return _ok(request)

    client = _client(handler)
    vectors = client.embed_documents(["hello"])
    assert len(vectors) == 1
    assert attempts["n"] == 2


def test_raises_after_retries_exhausted() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"message": "down"})

    client = _client(handler)
    with pytest.raises(RuntimeError, match="embedding"):
        client.embed_documents(["hello"])


def test_rejects_wrong_dimension() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "output": {"embeddings": [{"text_index": 0, "embedding": [0.1] * 768}]},
            },
        )

    client = _client(handler)
    with pytest.raises(RuntimeError, match="dimension"):
        client.embed_documents(["hello"])


def test_empty_input_returns_empty_without_calls() -> None:
    def handler(request: httpx.Request) -> httpx.Response:  # pragma: no cover
        raise AssertionError("should not be called")

    client = _client(handler)
    assert client.embed_documents([]) == []
