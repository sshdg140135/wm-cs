"""内部接口：知识摄取（M1-T1.9）与检索（M2-T2.4 / T2.6）。

POST /internal/rag/ingest {type, id, versionId?} —— Java worker 消费 kb_events 后调用，幂等；
POST /internal/rag/query   {query, locale, topK} —— 混合检索（RRF）；
POST /internal/rag/faq-match {query, locale} —— FAQ 直答/引导；
鉴权走 X-Internal-Token（方案 §4 内部鉴权）。
"""

from __future__ import annotations

import logging
from typing import Any, Literal

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field

from app.settings import get_settings

log = logging.getLogger("app.routers.rag")

router = APIRouter(prefix="/internal/rag", tags=["internal"])

# 测试可替换的依赖容器（同模块属性 _deps）
_deps: Any = None
# 检索依赖容器（T2.4/T2.6）：retriever + faq_matcher
_retrieval_deps: Any = None
# 运行期依赖提供者（main.DepsManager，M3-T3.11 配置热重建）；测试直设 _deps 时优先 _deps
_deps_provider: Any = None


def require_internal_token(
    x_internal_token: str | None = Header(default=None, alias="X-Internal-Token"),
) -> None:
    expected = get_settings().internal_token
    if not expected or x_internal_token != expected:
        raise HTTPException(status_code=401, detail="invalid internal token")


class IngestRequest(BaseModel):
    type: Literal["article", "faq"]
    id: int = Field(gt=0)
    versionId: int | None = Field(default=None, gt=0)


def _pipeline() -> Any:
    deps = _deps if _deps is not None else getattr(_deps_provider, "ingest", None)
    if deps is None:
        raise HTTPException(status_code=503, detail="ingest dependencies not configured")
    return deps


async def _refresh_if_managed() -> None:
    """运行期依赖由 DepsManager 管理时（生产），先过 TTL 配置检查，配置变更会热重建。"""
    if _deps_provider is not None and _deps is None and _retrieval_deps is None:
        try:
            await _deps_provider.ensure_fresh()
        except Exception as e:
            log.warning("ai config refresh failed: %s", e)


@router.post("/ingest", dependencies=[Depends(require_internal_token)])
async def ingest(req: IngestRequest) -> dict[str, Any]:
    await _refresh_if_managed()
    pipeline = _pipeline()
    if req.type == "article":
        result = pipeline.ingest_article(req.id, req.versionId)
    else:
        result = pipeline.ingest_faq(req.id)
    return {"type": req.type, "id": req.id, **result}


class QueryRequest(BaseModel):
    query: str = Field(min_length=1)
    # locale 仅为兼容保留（2026-12-17 语种去实体化：检索不再按语种过滤/加权）
    locale: str = "en_US"
    topK: int = Field(default=20, gt=0, le=100)


class FaqMatchRequest(BaseModel):
    query: str = Field(min_length=1)
    locale: str = "en_US"  # 同上，仅为兼容保留


def _retrieval() -> Any:
    deps = _retrieval_deps if _retrieval_deps is not None else getattr(_deps_provider, "deps", None)
    if deps is None:
        raise HTTPException(status_code=503, detail="retrieval dependencies not configured")
    return deps


@router.post("/query", dependencies=[Depends(require_internal_token)])
async def query(req: QueryRequest) -> dict[str, Any]:
    """混合检索（T2.4）：返回片段（含来源 title / section_path / articleId）。"""
    await _refresh_if_managed()
    deps = _retrieval()
    chunks = deps.retriever.search(req.query, top_n=req.topK)
    return {"locale": req.locale, "chunks": chunks}


@router.post("/faq-match", dependencies=[Depends(require_internal_token)])
async def faq_match(req: FaqMatchRequest) -> dict[str, Any]:
    """FAQ 匹配（T2.6）：direct 直答 / suggest 引导 / miss。"""
    await _refresh_if_managed()
    deps = _retrieval()
    result = deps.faq_matcher.match(req.query)
    return {
        "decision": result.decision,
        "faqId": result.faq_id,
        "answerMd": result.answer_md,
        "locale": result.locale,
        "score": result.score,
        "suggestions": [
            {"faqId": s.faq_id, "question": s.question, "score": s.score}
            for s in result.suggestions
        ],
    }
