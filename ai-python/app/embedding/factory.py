"""向量化客户端工厂（M1-T1.9；M3-T3.11 支持后台配置驱动）。

build_embedding(settings) 为 env 兜底入口；build_embedding_from(cfg) 接受合并后的运行时配置。
"""

from __future__ import annotations

from app.ai_config import AiRuntimeConfig
from app.embedding.aliyun_embedding import AliyunEmbeddingClient
from app.settings import Settings


def build_embedding_from(cfg: AiRuntimeConfig) -> AliyunEmbeddingClient | object:
    if cfg.embedding_provider == "dev":
        from app.embedding.dev_embedding import DevEmbeddingClient

        return DevEmbeddingClient(dims=cfg.embedding_dims)
    return AliyunEmbeddingClient(
        api_key=cfg.embedding_api_key,
        base_url=cfg.embedding_base_url,
        model=cfg.embedding_model,
        dims=cfg.embedding_dims,
    )


def build_embedding(settings: Settings) -> AliyunEmbeddingClient | object:
    if settings.embedding_provider == "dev":
        from app.embedding.dev_embedding import DevEmbeddingClient

        return DevEmbeddingClient(dims=settings.embedding_dims)
    return AliyunEmbeddingClient(
        api_key=settings.dashscope_api_key,
        base_url=settings.dashscope_base_url,
        model=settings.aliyun_embedding_model,
        dims=settings.embedding_dims,
    )
