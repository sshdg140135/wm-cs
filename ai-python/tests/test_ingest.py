"""T1.9 验收：/internal/rag/ingest 幂等——读 MySQL → 切分 → 向量化 → 写 ES（双索引）+ 删旧。"""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.routers import rag as rag_module
from app.settings import get_settings


class FakeEs:
    def __init__(self) -> None:
        self.docs: dict[str, dict] = {}
        self.deleted_article_versions: list[int] = []
        self.deleted_faqs: list[int] = []
        self.refreshed = 0

    def bulk_index(self, index: str, docs: list[dict]) -> None:
        for d in docs:
            self.docs[d["_id"]] = {"index": index, **d}

    def delete_by_article_version(self, article_version_id: int) -> None:
        self.deleted_article_versions.append(article_version_id)
        self.docs = {
            k: v
            for k, v in self.docs.items()
            if str(v["_source"].get("article_version_id")) != str(article_version_id)
        }

    def delete_by_faq(self, faq_id: int) -> None:
        self.deleted_faqs.append(faq_id)
        self.docs = {
            k: v for k, v in self.docs.items() if str(v["_source"].get("faq_id")) != str(faq_id)
        }

    def refresh(self, index: str) -> None:
        self.refreshed += 1


class FakeEmbedding:
    def __init__(self) -> None:
        self.batches: list[list[str]] = []

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        self.batches.append(texts)
        return [[0.01] * 1024 for _ in texts]


class FakeRepo:
    """模拟 Java/MySQL 读一侧：返回文章版本内容。"""

    def __init__(self, article: dict | None = None, faq: dict | None = None) -> None:
        self.article = article
        self.faq = faq

    def get_article(self, article_id: int, version_id: int | None = None) -> dict | None:
        return self.article

    def get_faq(self, faq_id: int) -> dict | None:
        return self.faq


@pytest.fixture()
def deps(monkeypatch):
    from app.ingest.pipeline import IngestPipeline

    es = FakeEs()
    emb = FakeEmbedding()
    repo = FakeRepo()
    pipeline = IngestPipeline(repo, emb, es)
    monkeypatch.setattr(rag_module, "_deps", pipeline)
    ctx = type("Ctx", (), {"es": es, "embedding": emb, "repo": repo})()
    return ctx


def _post(path: str, body: dict, token: str | None = None):
    """不经 lifespan 发请求：TestClient(app) 不进入 with，避免重装配 pipeline 覆盖 fixture 注入。"""
    headers = {"X-Internal-Token": token if token is not None else get_settings().internal_token}
    return TestClient(app).post(path, json=body, headers=headers)


ARTICLE = {
    "article_id": 7,
    "version_id": 70,
    "locale": "en_US",
    "title": "Customs Guide",
    "content_md": "# Customs\n\n## Hold\n\nPay duties.\n\n## Docs\n\nID and receipt.",
    "tags": ["customs"],
    "status": "published",
}


def test_ingest_article_writes_chunks_and_is_idempotent(deps) -> None:
    deps.repo.article = ARTICLE
    r1 = _post("/internal/rag/ingest", {"type": "article", "id": 7})
    assert r1.status_code == 200
    payload = r1.json()
    assert payload["chunks"] >= 1
    assert all(str(v["_source"]["article_id"]) == "7" for v in deps.es.docs.values())
    assert all(len(v["_source"]["embedding"]) == 1024 for v in deps.es.docs.values())
    first_ids = sorted(deps.es.docs.keys())

    # 二次调用：先删旧再写（同一批确定性 chunk_id），文档集合不变
    r2 = _post("/internal/rag/ingest", {"type": "article", "id": 7})
    assert r2.status_code == 200
    assert sorted(deps.es.docs.keys()) == first_ids
    assert 70 in deps.es.deleted_article_versions


def test_ingest_unpublished_article_is_skipped_and_cleaned(deps) -> None:
    deps.repo.article = {**ARTICLE, "status": "draft"}
    r = _post("/internal/rag/ingest", {"type": "article", "id": 7})
    assert r.status_code == 200
    assert r.json()["status"] == "skipped"
    assert r.json()["chunks"] == 0
    assert deps.es.docs == {}
    assert 70 in deps.es.deleted_article_versions


def test_ingest_faq(deps) -> None:
    deps.repo.faq = {
        "id": 3,
        "status": "published",
        "category": "tracking",
        "variants": [
            {"locale": "en_US", "question": "Where is my parcel?"},
            {"locale": "ar_SA", "question": "أين شحنتي؟"},
        ],
        "answers": [
            {"locale": "en_US", "answer_md": "Track with your number."},
            {"locale": "ar_SA", "answer_md": "استخدم رقم التتبع."},
        ],
    }
    r = _post("/internal/rag/ingest", {"type": "faq", "id": 3})
    assert r.status_code == 200
    assert r.json()["chunks"] == 2
    sources = [v["_source"] for v in deps.es.docs.values()]
    assert all(str(s["faq_id"]) == "3" for s in sources)
    assert any(s["locale"] == "ar_SA" for s in sources)
    # 写入 faq_variants 别名索引，且先删旧
    assert all(v["index"] == "faq_variants" for v in deps.es.docs.values())
    assert 3 in deps.es.deleted_faqs


def test_ingest_requires_internal_token(deps) -> None:
    deps.repo.article = ARTICLE
    token = get_settings().internal_token
    assert token, "测试环境必须配置 internal_token"
    missing = TestClient(app).post("/internal/rag/ingest", json={"type": "article", "id": 7})
    assert missing.status_code == 401
    wrong = _post("/internal/rag/ingest", {"type": "article", "id": 7}, token="wrong")
    assert wrong.status_code == 401
    ok = _post("/internal/rag/ingest", {"type": "article", "id": 7}, token=token)
    assert ok.status_code == 200


def test_ingest_rejects_unknown_type(deps) -> None:
    r = _post("/internal/rag/ingest", {"type": "movie", "id": 1})
    assert r.status_code == 422


def test_ingest_missing_article_is_skipped(deps) -> None:
    deps.repo.article = None
    r = _post("/internal/rag/ingest", {"type": "article", "id": 999})
    assert r.status_code == 200
    assert r.json()["status"] == "skipped"
