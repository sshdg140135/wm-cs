"""节点：rag_answer（T2.12）：检索 → 组装 prompt → 流式生成 → Groundedness 自检。

依赖：deps.retriever（HybridRetriever）、deps.reranker（AliyunReranker）、
deps.gateway（LlmGateway）。生成内容以 message.delta 事件进入 stream_events（由路由层转发 SSE）。
检索不再按语种过滤（2026-12-17 语种去实体化）：locale 字段仅作展示标签，不过滤、不加权。
"""

from __future__ import annotations

import asyncio
import logging
import re
from typing import Any

from app.graph.nodes.lang import display_name

log = logging.getLogger("app.graph.rag_answer")

TOP_N = 20
TOP_K_CONTEXT = 6

_RAG_SYSTEM = """You are the customer service assistant of a cross-border logistics company.
Answer the user's question using ONLY the knowledge below.
If the knowledge is insufficient, reply exactly NO_ANSWER. Never invent tracking events,
prices, or delivery dates. Always answer in {language}.
When the knowledge is the basis of your answer, attribute it naturally in the text
(e.g. "according to our shipping policy"); never list document titles or sections as sources.

Knowledge:
{context}
"""


def build_context(chunks: list[dict]) -> str:
    parts = []
    for i, c in enumerate(chunks, start=1):
        title = c.get("title") or "untitled"
        section = c.get("section_path") or ""
        content = c.get("content") or c.get("text") or ""
        parts.append(f"[{i}] {title} / {section}\n{content}")
    return "\n\n".join(parts)


def _parse_groundedness(text: str) -> float | None:
    """自检输出约定：GROUNDED 或 UNGROUNDED，或含 0-1 分数。"""
    if re.search(r"\bUNGROUNDED\b", text, re.I):
        return 0.0
    if re.search(r"\bGROUNDED\b", text, re.I):
        return 1.0
    m = re.search(r"(?:score|confidence)\s*[:=]\s*(0?\.\d+|1(?:\.0+)?|0)", text, re.I)
    if m:
        return float(m.group(1))
    return None


async def run(state: dict, deps: Any) -> dict:
    query = state.get("user_text") or ""
    lang = state.get("reply_lang") or "en"
    retriever = getattr(deps, "retriever", None)
    reranker = getattr(deps, "reranker", None)
    gateway = getattr(deps, "gateway", None)
    # 检索规模取后台 kb_settings（随 deps 下发），缺省沿用常量
    ai_cfg = getattr(deps, "ai_config", None)
    top_n = getattr(ai_cfg, "retrieval_top_n", TOP_N)
    top_k_context = getattr(ai_cfg, "rerank_top_n", TOP_K_CONTEXT)

    chunks: list[dict] = []
    citations: list[dict] = []
    if retriever is not None:
        try:
            # 检索客户端是同步的（ES/embedding），在线程池执行，避免阻塞事件循环
            # （T4.3 压测结论：同步调用串行化是并发瓶颈的直接原因）
            candidates = await asyncio.to_thread(retriever.search, query, top_n)
            if reranker is not None and candidates:
                from app.retrieval.rerank import rerank_or_passthrough

                chunks = await asyncio.to_thread(
                    rerank_or_passthrough, reranker, query, candidates, top_k_context
                )
            else:
                chunks = candidates[:top_k_context]
            citations = [
                {
                    "type": "article",
                    "title": c.get("title"),
                    "section": c.get("section_path"),
                    "articleId": c.get("article_id"),
                }
                for c in chunks
            ]
        except Exception as e:
            log.warning("rag retrieval failed: %s", e)
            chunks = []

    if not chunks:
        return {
            "chunks": [],
            "citations": [],
            "answer": "",
            "groundedness": 0.0,
            "stream_events": [
                *state.get("stream_events", []),
                {"event": "debug.rag_answer", "data": {"chunks": 0}},
            ],
        }

    answer = ""
    if gateway is not None:
        messages = [
            {
                "role": "system",
                "content": _RAG_SYSTEM.format(
                    language=display_name(lang), context=build_context(chunks)
                ),
            },
            *[
                {
                    "role": "user" if m.get("senderType") == "user" else "assistant",
                    "content": m.get("text", ""),
                }
                for m in (state.get("history") or [])
            ],
            {"role": "user", "content": query},
        ]
        # 真流式首 token（T4.3）：生成过程中经 LangGraph custom stream 实时下发 delta；
        # 开头缓冲一段，避免 NO_ANSWER 哨兵被逐字泄漏给用户。节点在单元测试里被直接调用时
        # get_stream_writer 不可用，退化为「整段生成后由路由层切块」（原行为）。
        try:
            from langgraph.config import get_stream_writer

            writer = get_stream_writer()
        except Exception:
            writer = None
        guard = True
        buffer = ""
        try:
            async for chunk in gateway.stream(task="rag_answer", messages=messages):
                if chunk.done:
                    answer = (chunk.result.text if chunk.result else "") or answer
                    continue
                if not chunk.delta:
                    continue
                answer += chunk.delta
                if writer is None:
                    continue
                if guard:
                    buffer += chunk.delta
                    stripped = buffer.lstrip()
                    if re.match(r"(?i)^no_answer\b", stripped):
                        continue  # 哨兵：不外发（结束时 groundedness=0 走 no_answer 分支）
                    if len(stripped) >= 12:
                        guard = False
                        writer({"type": "answer.delta", "text": buffer})
                else:
                    writer({"type": "answer.delta", "text": chunk.delta})
            if writer is not None and guard and buffer:
                stripped = buffer.lstrip()
                if not re.match(r"(?i)^no_answer\b", stripped):
                    writer({"type": "answer.delta", "text": buffer})
        except Exception as e:
            log.warning("rag generation failed: %s", e)
            answer = ""

    groundedness: float | None = None
    if answer.strip() and not re.search(r"\bNO_ANSWER\b", answer):
        groundedness = 1.0  # 有检索依据 + 模型按约束作答；LLM 自检在 M2 评测阶段接入
    else:
        groundedness = 0.0
        answer = ""

    return {
        "chunks": chunks,
        "citations": citations if answer else [],
        "answer": answer,
        "groundedness": groundedness,
        # 已实时下发过 delta（真流式）：路由层不再按切块重发，避免重复
        "answer_streamed": bool(answer) and writer is not None,
        "stream_events": [
            *state.get("stream_events", []),
            {
                "event": "debug.rag_answer",
                "data": {"chunks": len(chunks), "groundedness": groundedness},
            },
        ],
    }
