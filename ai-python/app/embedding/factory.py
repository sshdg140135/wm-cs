"""向量化客户端工厂：按 settings.embedding_provider 选择实现（M1-T1.9）。"""

from __future__ import annotations

from app.embedding.aliyun_embedding import AliyunEmbeddingClient
from app.settings import Settings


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
