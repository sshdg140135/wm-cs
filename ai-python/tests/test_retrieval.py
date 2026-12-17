"""T2.4 验收：ES kNN top-40 + BM25 top-40 → RRF 融合 top-20；片段含来源。"""

from app.retrieval.hybrid import HybridRetriever, rrf_fuse


def _hit(id_: str, score: float, **source) -> dict:
    return {"_id": id_, "_score": score, "_source": {"title": f"t{id_}", **source}}


def test_rrf_fusion_ranking() -> None:
    # A 在向量第 1、BM25 第 2；B 在向量第 2、BM25 第 1；C 只有向量第 3
    vector = [_hit("A", 0.9), _hit("B", 0.8), _hit("C", 0.7)]
    bm25 = [_hit("B", 12.0), _hit("A", 10.0)]
    fused = rrf_fuse([vector, bm25], k=60)
    ids = [f["chunk_id"] for f in fused]
    # A、B 同分（1/61+1/62），并列第一；C 2/63 更低
    assert set(ids[:2]) == {"A", "B"}
    assert ids[2] == "C"
    # 融合分按 1/(k+rank) 累加
    a = next(f for f in fused if f["chunk_id"] == "A")
    assert abs(a["score"] - (1 / 61 + 1 / 62)) < 1e-9


def test_rrf_dedupes_and_merges_source_fields() -> None:
    vector = [_hit("A", 0.9, section_path="s1")]
    bm25 = [_hit("A", 5.0, content="hello")]
    fused = rrf_fuse([vector, bm25], k=60)
    assert len(fused) == 1
    assert fused[0]["section_path"] == "s1"
    assert fused[0]["content"] == "hello"


def test_hybrid_retriever_queries_both_paths_and_filters_status() -> None:
    calls: list[dict] = []

    class FakeEs:
        def knn_search(self, index: str, vector: list[float], k: int, filters: dict) -> list[dict]:
            calls.append({"path": "knn", "index": index, "k": k, "filters": filters})
            return [_hit("A", 0.9), _hit("B", 0.8)]

        def bm25_search(self, index: str, query: str, k: int, filters: dict) -> list[dict]:
            calls.append({"path": "bm25", "index": index, "k": k, "filters": filters})
            return [_hit("B", 3.0), _hit("C", 2.0)]

    class FakeEmbedding:
        def embed_query(self, text: str) -> list[float]:
            return [0.1] * 1024

    retriever = HybridRetriever(es=FakeEs(), embedding=FakeEmbedding(), top_k_each=40)
    results = retriever.search("where is my parcel")
    assert {c["path"] for c in calls} == {"knn", "bm25"}
    assert all(c["k"] == 40 for c in calls)
    assert all(c["filters"]["status"] == "published" for c in calls)
    assert next(r["chunk_id"] for r in results) in {"A", "B"}
    assert results[0]["title"]  # 片段含来源 title


def test_hybrid_returns_at_most_top_n() -> None:
    class FakeEs:
        def knn_search(self, index, vector, k, filters):
            return [_hit(f"v{i}", 1.0 - i * 0.01) for i in range(40)]

        def bm25_search(self, index, query, k, filters):
            return [_hit(f"b{i}", 10 - i * 0.1) for i in range(40)]

    class FakeEmbedding:
        def embed_query(self, text):
            return [0.1] * 1024

    r = HybridRetriever(es=FakeEs(), embedding=FakeEmbedding(), top_k_each=40)
    assert len(r.search("q", top_n=20)) == 20


def test_no_locale_filter_or_boost() -> None:
    """2026-12-17 语种去实体化：locale 不进 filters、不加权，完全按相关性排序。"""
    filters_seen: list[dict] = []

    class FakeEs:
        def knn_search(self, index, vector, k, filters):
            filters_seen.append(dict(filters))
            return [_hit("en1", 0.9, locale="en_US"), _hit("ar1", 0.85, locale="ar_SA")]

        def bm25_search(self, index, query, k, filters):
            return []

    class FakeEmbedding:
        def embed_query(self, text):
            return [0.1] * 1024

    r = HybridRetriever(es=FakeEs(), embedding=FakeEmbedding())
    results = r.search("q", top_n=2)
    assert "locale" not in filters_seen[0]
    assert [c["chunk_id"] for c in results] == ["en1", "ar1"]
