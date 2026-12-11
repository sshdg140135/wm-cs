"""成本计算（M2-T2.2）：按官方单价表把 tokens 折算为 USD（design.md §6.8 / 方案 §8.4）。

单价单位：USD / 1M tokens（输入、输出分开）。模型替换时只改这张表。
"""

from __future__ import annotations

# model -> (input usd per 1M tokens, output usd per 1M tokens)
MODEL_PRICE: dict[str, tuple[float, float]] = {
    "gpt-4.1": (2.0, 8.0),
    "gpt-4.1-mini": (0.4, 1.6),
    "gpt-4.1-nano": (0.1, 0.4),
    "gpt-5-mini": (0.25, 2.0),
    "gpt-4o": (2.5, 10.0),
    "qwen3.7-text-rerank": (0.0, 0.0),  # rerank 按次计费，不计 tokens
}

_TOKENS_PER_MILLION = 1_000_000


def estimate_cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    price = MODEL_PRICE.get(model)
    if price is None:
        return 0.0
    in_price, out_price = price
    return (input_tokens * in_price + output_tokens * out_price) / _TOKENS_PER_MILLION
