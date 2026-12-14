"""M3-T3.11 验收：AI 依赖配置合并（后台优先 / env 兜底 / 密钥回落）与 TTL 缓存指纹。"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.ai_config import AiConfigCache, merge_config


def _settings(**overrides):
    base = dict(
        openai_api_key="env-key",
        openai_base_url="https://env.llm/v1",
        openai_model_small="m-small",
        openai_model_medium="m-medium",
        openai_model_large="m-large",
        openai_model_fallback="m-fallback",
        embedding_provider="dev",
        embedding_dims=1024,
        dashscope_api_key="env-dash",
        dashscope_base_url="https://env.dash",
        aliyun_embedding_model="text-embedding-v4",
        aliyun_rerank_model="qwen3.7-text-rerank",
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def test_empty_backend_falls_back_to_env():
    cfg = merge_config({}, _settings())
    assert cfg.gateway_enabled is True
    assert cfg.llm_api_key == "env-key"
    assert cfg.llm_models["large"] == "m-large"
    assert cfg.embedding_provider == "dev"
    assert cfg.rerank_api_key == "env-dash"
    assert cfg.retrieval_top_n == 20
    assert cfg.faq_direct_threshold == 0.86


def test_backend_overrides_env_and_empty_secret_keeps_env():
    raw = {
        "ai_llm": {
            "apiKey": "",  # 空 → 回落 env 密钥
            "baseUrl": "https://backend.llm/v1",
            "modelLarge": "big-model",
            "temperature": 0.5,
        },
        "ai_embedding": {"provider": "dashscope", "dims": 1024},
        "ai_rerank": {"enabled": False, "topN": 4},
        "kb_settings": {"retrievalTopN": 30, "faqDirectThreshold": 0.9},
    }
    cfg = merge_config(raw, _settings())
    assert cfg.llm_api_key == "env-key"  # 后台空 → env 兜底
    assert cfg.llm_base_url == "https://backend.llm/v1"
    assert cfg.llm_models["large"] == "big-model"
    assert cfg.llm_temperature == 0.5
    assert cfg.embedding_provider == "dashscope"
    assert cfg.rerank_enabled is False
    assert cfg.rerank_top_n == 4
    assert cfg.retrieval_top_n == 30
    assert cfg.faq_direct_threshold == 0.9


def test_no_key_anywhere_disables_gateway():
    cfg = merge_config({"ai_llm": {"apiKey": ""}}, _settings(openai_api_key=""))
    assert cfg.gateway_enabled is False


def test_no_dashscope_key_disables_rerank_by_default():
    """无 DashScope 密钥时即便后台 enabled=true 也不能构造重排器（否则每回合 2s 超时+告警噪音）。"""
    cfg = merge_config({"ai_rerank": {"enabled": True}}, _settings(dashscope_api_key=""))
    assert cfg.rerank_enabled is False


def test_explicit_backend_disable_wins_but_key_enables_when_configured():
    # 后台 enabled=false 优先
    cfg = merge_config({"ai_rerank": {"enabled": False}}, _settings(dashscope_api_key="env-dash"))
    assert cfg.rerank_enabled is False
    # 后台配了重排密钥 → 启用
    cfg2 = merge_config(
        {"ai_rerank": {"enabled": True, "apiKey": "sk-rerank"}},
        _settings(dashscope_api_key=""),
    )
    assert cfg2.rerank_enabled is True


def test_backend_key_enables_gateway_without_env():
    cfg = merge_config({"ai_llm": {"apiKey": "sk-backend"}}, _settings(openai_api_key=""))
    assert cfg.gateway_enabled is True
    assert cfg.llm_api_key == "sk-backend"


class FakeClient:
    def __init__(self) -> None:
        self.calls = 0
        self.fail = False
        self.payload: dict = {}

    async def fetch(self) -> dict:
        self.calls += 1
        if self.fail:
            raise RuntimeError("java down")
        return self.payload


@pytest.mark.asyncio
async def test_cache_ttl_and_fingerprint_change():
    now = [0.0]
    client = FakeClient()
    cache = AiConfigCache(client, _settings(), ttl_seconds=30, clock=lambda: now[0])

    client.payload = {"kb_settings": {"retrievalTopN": 20}, "fingerprint": "fp-1"}
    cfg1 = await cache.get()
    assert cfg1.fingerprint == "fp-1"
    assert cfg1.retrieval_top_n == 20

    # TTL 内不再拉取
    client.payload = {"kb_settings": {"retrievalTopN": 99}, "fingerprint": "fp-2"}
    cfg2 = await cache.get()
    assert cfg2.fingerprint == "fp-1"
    assert client.calls == 1

    # TTL 过期后拉到新指纹
    now[0] = 31.0
    cfg3 = await cache.get()
    assert cfg3.fingerprint == "fp-2"
    assert cfg3.retrieval_top_n == 99


@pytest.mark.asyncio
async def test_cache_stale_if_error():
    now = [0.0]
    client = FakeClient()
    cache = AiConfigCache(client, _settings(), ttl_seconds=30, clock=lambda: now[0])

    client.payload = {"fingerprint": "fp-ok", "kb_settings": {"retrievalTopN": 25}}
    first = await cache.get()
    assert first.retrieval_top_n == 25

    now[0] = 31.0
    client.fail = True
    stale = await cache.get()
    assert stale.fingerprint == "fp-ok"  # 拉取失败用旧值
    assert stale.retrieval_top_n == 25


@pytest.mark.asyncio
async def test_java_unavailable_uses_env_fallback():
    client = FakeClient()
    client.fail = True
    cache = AiConfigCache(client, _settings(), ttl_seconds=30, clock=lambda: 0.0)
    cfg = await cache.get()
    assert cfg.fingerprint == "env-fallback"
    assert cfg.llm_api_key == "env-key"
    assert cfg.gateway_enabled is True
