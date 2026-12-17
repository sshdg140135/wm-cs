"""内部接口：机器人回合（M2-T2.7，方案 §7.4 / §8）。

POST /internal/ai/respond（SSE）：事件词汇与用户端一致（message.started / message.delta /
tool.step / citation / message.completed / error）。Python 无跨轮状态，单轮执行图。
"""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator
from typing import Any

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.routers.rag import require_internal_token
from app.settings import get_settings

log = logging.getLogger("app.routers.respond")

router = APIRouter(prefix="/internal/ai", tags=["internal"])

# 测试可替换的依赖容器（与 rag 路由同风格）
_deps: Any = None
# 运行期依赖提供者（main.DepsManager，M3-T3.11 配置热重建）；测试直设 _deps 时优先 _deps
_deps_provider: Any = None


class HistoryMessage(BaseModel):
    senderType: str = "user"
    text: str = ""


class RespondMessage(BaseModel):
    type: str = "text"
    text: str


class RespondRequest(BaseModel):
    conversationId: str
    botVersionId: int = Field(default=0, ge=0)
    replyLocale: str = "en_US"
    supportedLocales: list[str] = Field(default_factory=lambda: ["en_US", "ar_SA"])
    message: RespondMessage
    history: list[HistoryMessage] = Field(default_factory=list)
    slots: dict[str, Any] = Field(default_factory=dict)
    traceId: str = ""


def _event(name: str, data: dict) -> str:
    return f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def _stream(state: dict) -> AsyncIterator[str]:
    from app.graph.build import build_graph
    from app.llm.observer import bind_llm_context

    provider = _deps_provider
    if provider is not None and _deps is None:
        try:
            await provider.ensure_fresh()  # TTL 缓存内零开销；配置变更后热重建
        except Exception as e:
            log.warning("ai config refresh failed: %s", e)
    deps = _deps if _deps is not None else getattr(provider, "deps", None)
    message_id = f"msg_{state['trace_id'][:8] or 'local'}"
    # llm_call_log 上下文（T2.2）：本回合所有 LLM 调用共用 trace
    bind_llm_context(state["trace_id"], state.get("conversation_id"))
    yield _event("message.started", {"messageId": message_id})

    # 运行时配置（T2.15）：带 5min 缓存；失败时为空 → 节点按默认阈值
    config_cache = getattr(deps, "runtime_config_cache", None)
    if config_cache is not None and state.get("bot_version_id"):
        try:
            state["config"] = await config_cache.get(
                state["bot_version_id"], state.get("reply_locale") or "en_US"
            )
        except Exception as e:
            log.warning("runtime config unavailable: %s", e)

    try:
        graph = build_graph(deps)
        # 真流式（T4.3）：rag_answer 在生成过程中经 custom stream 实时下发 answer.delta，
        # 其余节点仍走状态；values 流拿到最终状态。
        result: dict = {}
        streamed_answer = ""
        async for mode, payload in graph.astream(state, stream_mode=["custom", "values"]):
            if mode == "values" and isinstance(payload, dict):
                result = payload
            elif (
                mode == "custom"
                and isinstance(payload, dict)
                and payload.get("type") == "answer.delta"
            ):
                text = payload.get("text") or ""
                if text:
                    streamed_answer += text
                    yield _event("message.delta", {"messageId": message_id, "text": text})
    except Exception as e:
        log.exception("graph execution failed")
        yield _event("error", {"code": "CS-AI-500", "message": str(e)})
        return

    # 节点产生的过程事件（tool.step 等）按顺序转发；debug.* 不外发
    for ev in result.get("stream_events") or []:
        name = ev.get("event", "")
        if name.startswith("debug."):
            continue
        yield _event(name, ev.get("data") or {})

    answer = result.get("answer") or ""
    # 未实时流式的分支（FAQ 直答/工具/兜底话术等）：整段按块下发，保持 Widget 只消费 delta 的协议。
    # 已实时流式（rag_answer answer_streamed）则跳过，避免重复。
    unsent = answer
    if result.get("answer_streamed"):
        unsent = answer[len(streamed_answer) :] if answer.startswith(streamed_answer) else ""
    if unsent:
        for piece in _chunks(unsent):
            yield _event("message.delta", {"messageId": message_id, "text": piece})

    for citation in result.get("citations") or []:
        yield _event("citation", citation)

    yield _event(
        "message.completed",
        {
            "messageId": message_id,
            # locale 字段为观测字段：实际回复语言（语言码，如 zh/en/ar）；UI locale 另见 replyLocale
            "locale": result.get("reply_lang") or result.get("language") or "en",
            "replyLocale": state.get("reply_locale"),
            "reply": answer,
            "intent": result.get("intent"),
            "citations": result.get("citations") or [],
            "card": result.get("card"),  # 查件富卡片（T3.6）；非查件为 None
            "slots": result.get("slots") or state.get("slots") or {},
            "handoff": None,
        },
    )


def _chunks(text: str, size: int = 48) -> list[str]:
    return [text[i : i + size] for i in range(0, len(text), size)] or [""]


@router.post("/respond", dependencies=[Depends(require_internal_token)])
async def respond(req: RespondRequest):
    state = {
        "conversation_id": req.conversationId,
        "bot_version_id": req.botVersionId,
        "reply_locale": req.replyLocale,
        "supported_locales": req.supportedLocales,
        "user_text": req.message.text,
        "history": [m.model_dump() for m in req.history],
        "slots": dict(req.slots),
        "trace_id": req.traceId or get_settings().new_trace_id(),
        "config": {},
        "stream_events": [],
    }
    return StreamingResponse(_stream(state), media_type="text/event-stream")
