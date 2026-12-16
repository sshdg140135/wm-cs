"""AI 依赖配置（M3-T3.11 后台化）：LLM / 向量模型 / 重排模型 / 知识库业务参数。

Java 是唯一事实源（config_entry 四键：ai_llm / ai_embedding / ai_rerank / kb_settings），
Python 按 TTL 拉取；拉取失败用 env（settings）兜底，保证无 Java 时本地联调不受影响。

字段合并规则：后台值为空/缺失 → 用 env/settings 值；后台有值 → 后台优先。
密钥语义：后台 apiKey 为空 → 用 env 密钥（方案约定密钥走 Secret，后台可不配）。
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Protocol

log = logging.getLogger("app.ai_config")

DEFAULT_TTL_SECONDS = 30  # 配置变更为低频操作；30s 内生效足够，且重建代价可控


class AiConfigClientLike(Protocol):
    async def fetch(self) -> dict[str, Any]: ...


@dataclass
class AiRuntimeConfig:
    """合并后的运行时配置（每次装配依赖时构造）。"""

    gateway_enabled: bool = False
    llm_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_models: dict[str, str] = field(default_factory=dict)
    llm_temperature: float = 0.2
    llm_timeout: float = 30.0

    embedding_provider: str = "dashscope"
    embedding_api_key: str = ""
    embedding_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    embedding_model: str = "text-embedding-v4"
    embedding_dims: int = 1024

    rerank_enabled: bool = True
    rerank_api_key: str = ""
    rerank_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    rerank_model: str = "qwen3.7-text-rerank"
    rerank_top_n: int = 6
    rerank_timeout: float = 2.0

    retrieval_top_n: int = 20
    top_k_each: int = 40
    faq_direct_threshold: float = 0.86
    faq_suggest_threshold: float = 0.72
    chunk_max_tokens: int = 600
    chunk_overlap_tokens: int = 80
    max_suggestions: int = 3
    fingerprint: str = ""


def _sec(value: Any, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def merge_config(raw: dict[str, Any], settings: Any) -> AiRuntimeConfig:
    """后台配置（可为空 dict）与 env settings 合并；后台字段优先，空值回落 env。"""
    llm = raw.get("ai_llm") or {}
    emb = raw.get("ai_embedding") or {}
    rer = raw.get("ai_rerank") or {}
    kb = raw.get("kb_settings") or {}

    def pick(backend: dict[str, Any], key: str, env_value: Any) -> Any:
        v = backend.get(key)
        if v is None or (isinstance(v, str) and v.strip() == ""):
            return env_value
        return v

    llm_key = pick(llm, "apiKey", settings.openai_api_key)
    emb_provider = pick(emb, "provider", settings.embedding_provider)
    emb_key = pick(emb, "apiKey", settings.dashscope_api_key)
    rerank_key = pick(rer, "apiKey", settings.dashscope_api_key)

    return AiRuntimeConfig(
        gateway_enabled=bool(llm_key),
        llm_api_key=llm_key,
        llm_base_url=str(pick(llm, "baseUrl", settings.openai_base_url)),
        llm_models={
            "small": str(pick(llm, "modelSmall", settings.openai_model_small)),
            "medium": str(pick(llm, "modelMedium", settings.openai_model_medium)),
            "large": str(pick(llm, "modelLarge", settings.openai_model_large)),
            "fallback": str(pick(llm, "modelFallback", settings.openai_model_fallback)),
        },
        llm_temperature=_sec(llm.get("temperature"), 0.2),
        llm_timeout=_sec(llm.get("timeoutSeconds"), 30.0),
        embedding_provider=str(emb_provider),
        embedding_api_key=emb_key,
        embedding_base_url=str(pick(emb, "baseUrl", settings.dashscope_base_url)),
        embedding_model=str(pick(emb, "model", settings.aliyun_embedding_model)),
        embedding_dims=_int(pick(emb, "dims", settings.embedding_dims), 1024),
        # 无密钥则无法调用远端重排（否则每回合带 Bearer 空串请求必败）；RRF 原序即降级路径
        rerank_enabled=bool(rer.get("enabled", True)) and bool(rerank_key),
        rerank_api_key=rerank_key,
        rerank_base_url=str(pick(rer, "baseUrl", settings.dashscope_base_url)),
        rerank_model=str(pick(rer, "model", settings.aliyun_rerank_model)),
        rerank_top_n=_int(rer.get("topN"), 6),
        rerank_timeout=_sec(rer.get("timeoutSeconds"), 2.0),
        retrieval_top_n=_int(kb.get("retrievalTopN"), 20),
        top_k_each=_int(kb.get("topKEach"), 40),
        faq_direct_threshold=_sec(kb.get("faqDirectThreshold"), 0.86),
        faq_suggest_threshold=_sec(kb.get("faqSuggestThreshold"), 0.72),
        chunk_max_tokens=_int(kb.get("chunkMaxTokens"), 600),
        chunk_overlap_tokens=_int(kb.get("chunkOverlapTokens"), 80),
        max_suggestions=_int(kb.get("maxSuggestions"), 3),
        fingerprint=str(raw.get("fingerprint") or ""),
    )


class AiConfigCache:
    """TTL 缓存 + 指纹：命中期内直接返回；拉取失败用上一次结果（stale-if-error）。"""

    def __init__(
        self,
        client: AiConfigClientLike,
        settings: Any,
        ttl_seconds: int = DEFAULT_TTL_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._client = client
        self._settings = settings
        self._ttl = ttl_seconds
        self._clock = clock
        self._entry: tuple[float, AiRuntimeConfig] | None = None

    async def get(self, force: bool = False) -> AiRuntimeConfig:
        now = self._clock()
        if not force and self._entry is not None and self._entry[0] > now:
            return self._entry[1]
        try:
            raw = await self._client.fetch()
            cfg = merge_config(raw, self._settings)
        except Exception as e:
            log.warning("ai config fetch failed, using env fallback: %s", e)
            if self._entry is not None:
                return self._entry[1]
            cfg = merge_config({}, self._settings)
            cfg.fingerprint = "env-fallback"
        self._entry = (now + self._ttl, cfg)
        return cfg
