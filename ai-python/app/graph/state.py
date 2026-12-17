"""LangGraph 单轮状态（M2-T2.7，方案 §8.1）。

Python 侧完全无状态：Java 每轮传最近 N 条历史 + 槽位，图仅在单轮内存执行（方案 §2.1-1）。
"""

from __future__ import annotations

from typing import Any, Literal, TypedDict

Route = Literal["faq", "rag", "tool", "smalltalk", "handoff"]


class BotState(TypedDict, total=False):
    # ---- 输入（Java 下发） ----
    conversation_id: str
    reply_locale: str
    supported_locales: list[str]
    bot_version_id: int
    user_text: str
    history: list[dict[str, Any]]
    slots: dict[str, Any]
    trace_id: str
    config: dict[str, Any]

    # ---- 中间态 ----
    language: str  # 检测到的语言码（ISO 639-1，无信号时回落 UI locale，仅供观测）
    reply_lang: str  # 本轮回复语言码（决议结果，全局唯一权威；2026-12-17 语种去实体化）
    guard_input: dict[str, Any]  # {pass_: bool, reason: str | None}
    intent: str
    entities: dict[str, Any]
    sentiment: float
    route: Route
    faq_hit: dict[str, Any] | None
    suggestions: list[dict[str, Any]]
    chunks: list[dict[str, Any]]
    tool_calls: list[dict[str, Any]]
    groundedness: float | None
    # 流式输出缓冲：每轮节点向 SSE 推送的文本（由 respond 路由消费）
    stream_events: list[dict[str, Any]]

    # ---- 输出 ----
    answer: str
    answer_streamed: bool  # answer 已生成时实时下发过 delta（T4.3 真流式；路由层不再重发）
    citations: list[dict[str, Any]]
    card: dict[str, Any] | None  # 查件富卡片（T3.6）：type=tracking + 轨迹
    handoff: dict[str, Any] | None
    slots_out: dict[str, Any]
    errors: list[str]
