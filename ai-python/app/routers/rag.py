"""内部接口：知识摄取（M1-T1.9）。

POST /internal/rag/ingest  {type: article|faq, id, versionId?} —— Java worker 消费 kb.events 后调用,
幂等；鉴权走 X-Internal-Token（方案 §4 内部鉴权）。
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
    if _deps is None:
        raise HTTPException(status_code=503, detail="ingest dependencies not configured")
    return _deps


@router.post("/ingest", dependencies=[Depends(require_internal_token)])
def ingest(req: IngestRequest) -> dict[str, Any]:
    pipeline = _pipeline()
    if req.type == "article":
        result = pipeline.ingest_article(req.id, req.versionId)
    else:
        result = pipeline.ingest_faq(req.id)
    return {"type": req.type, "id": req.id, **result}
