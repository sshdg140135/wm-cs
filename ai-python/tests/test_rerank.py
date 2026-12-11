"""T2.5 验收：qwen3.7-text-rerank 重排 top-20 → top-6；超时/失败降级为 RRF 顺序。"""

import httpx

from app.retrieval.rerank import AliyunReranker, rerank_or_passthrough


def _chunks(n: int) -> list[dict]:
    return [
        {"chunk_id": f"c{i}", "content": f"text {i}", "score": 1.0 - i * 0.01} for i in range(n)
    ]


def _ranker(handler, timeout: float = 2.0) -> AliyunReranker:
    return AliyunReranker(
        api_key="k",
        base_url="https://dashscope.test",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
        timeout=timeout,
    )


def test_rerank_reorders_by_relevance_score() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        import json

        body = json.loads(request.content)
        n = len(body["input"]["documents"])
        # 反向打分：最后一条最相关
        results = [{"index": i, "relevance_score": 0.1 * (i + 1)} for i in range(n)]
        return httpx.Response(
            200,
            json={
                "output": {
                    "results": sorted(results, key=lambda r: r["relevance_score"], reverse=True)
                }
            },
        )

    chunks = _chunks(20)
    out = _ranker(handler).rerank(query="q", chunks=chunks, top_n=6)
    assert len(out) == 6
    assert out[0]["chunk_id"] == "c19"
    assert out[0]["rerank_score"] == 2.0


def test_rerank_timeout_falls_back_to_input_order() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    chunks = _chunks(10)
    out = rerank_or_passthrough(_ranker(handler, timeout=0.01), query="q", chunks=chunks, top_n=6)
    assert [c["chunk_id"] for c in out] == [f"c{i}" for i in range(6)]


def test_rerank_5xx_falls_back() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="down")

    out = rerank_or_passthrough(_ranker(handler), query="q", chunks=_chunks(8), top_n=6)
    assert [c["chunk_id"] for c in out] == [f"c{i}" for i in range(6)]


def test_rerank_empty_chunks_returns_empty() -> None:
    def handler(request: httpx.Request) -> httpx.Response:  # pragma: no cover
        raise AssertionError("should not call API for empty chunks")

    assert rerank_or_passthrough(_ranker(handler), query="q", chunks=[], top_n=6) == []


def test_rerank_sends_query_and_documents() -> None:
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        import json

        seen.update(json.loads(request.content))
        return httpx.Response(
            200, json={"output": {"results": [{"index": 0, "relevance_score": 1.0}]}}
        )

    _ranker(handler).rerank(query="customs hold", chunks=_chunks(3), top_n=1)
    assert seen["input"]["query"] == "customs hold"
    assert len(seen["input"]["documents"]) == 3
    assert seen["model"] == "qwen3.7-text-rerank"
