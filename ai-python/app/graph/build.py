"""图装配（M2-T2.7，方案 §8.2）：单轮内存执行，无跨轮 checkpointer。

节点实现分布在 nodes/ 下，按任务逐个填充（T2.8-T2.14）。依赖以 deps 对象注入。
"""

from __future__ import annotations

from langgraph.graph import END, StateGraph

from app.graph.nodes import (
    faq_fast,
    guard_input,
    guard_output,
    handoff_node,
    ingest,
    no_answer,
    postprocess,
    rag_answer,
    route_node,
    smalltalk,
    tool_subgraph,
    understand,
)
from app.graph.state import BotState


def _sync(node, deps):
    # T4.3：直接在当前事件循环执行，不经 LangGraph 的线程池往返
    # （每个 astream 新建 ContextThreadPoolExecutor(max_workers=None)，每节点一次
    # executor 提交在高并发下是显著开销）。这些节点均为纯 CPU 微操作，无阻塞 IO；
    # 在同步节点内调用阻塞客户端（如 ES）必须自行 asyncio.to_thread 卸载。
    async def _run(state: BotState) -> dict:
        return node.run(state, deps)

    return _run


def _async(node, deps):
    async def _run(state: BotState) -> dict:
        return await node.run(state, deps)

    return _run


def build_graph(deps):
    g = StateGraph(BotState)

    g.add_node("ingest", _sync(ingest, deps))
    g.add_node("guard_input", _sync(guard_input, deps))
    g.add_node("understand", _async(understand, deps))
    g.add_node("router", _sync(route_node, deps))
    g.add_node("faq_fast", _async(faq_fast, deps))
    g.add_node("rag_answer", _async(rag_answer, deps))
    g.add_node("tool_subgraph", _async(tool_subgraph, deps))
    g.add_node("smalltalk", _async(smalltalk, deps))
    g.add_node("no_answer", _sync(no_answer, deps))
    g.add_node("handoff", _sync(handoff_node, deps))  # MVP 短路
    g.add_node("postprocess", _async(postprocess, deps))
    g.add_node("guard_output", _sync(guard_output, deps))

    g.set_entry_point("ingest")
    g.add_edge("ingest", "guard_input")
    g.add_conditional_edges(
        "guard_input",
        _after_guard,
        {"blocked": "postprocess", "ok": "understand"},
    )
    g.add_edge("understand", "router")
    g.add_conditional_edges(
        "router",
        lambda s: s["route"],
        {
            "faq": "faq_fast",
            "rag": "rag_answer",
            "tool": "tool_subgraph",
            "smalltalk": "smalltalk",
            "handoff": "handoff",
        },
    )
    g.add_edge("faq_fast", "postprocess")
    g.add_conditional_edges(
        "rag_answer",
        _after_rag,
        {"low": "no_answer", "ok": "postprocess"},
    )
    g.add_edge("tool_subgraph", "postprocess")
    g.add_edge("smalltalk", "postprocess")
    g.add_edge("no_answer", "postprocess")
    g.add_edge("handoff", "postprocess")
    g.add_edge("postprocess", "guard_output")
    g.add_edge("guard_output", END)
    return g.compile()


def _after_guard(state: BotState) -> str:
    guard = state.get("guard_input") or {}
    return "blocked" if not guard.get("pass_", True) else "ok"


def _after_rag(state: BotState) -> str:
    thresholds = (state.get("config") or {}).get("thresholds") or {}
    min_score = float(thresholds.get("groundedness_min", 0.70))
    groundedness = state.get("groundedness")
    if groundedness is None:
        return "ok"
    return "low" if groundedness < min_score else "ok"
