"""节点：router（T2.11）：纯规则路由（design.md §6.3 意图体系）。"""

from __future__ import annotations

import logging
from typing import Any

log = logging.getLogger("app.graph.route")

HANDOFF_INTENTS = {"request_human"}
TOOL_INTENTS = {
    "tracking_status",
    "delivery_estimate",
    "exception_status",
}
SMALLTALK_INTENTS = {"greeting", "smalltalk"}


def run(state: dict, deps: Any) -> dict:
    intent = state.get("intent") or "other"
    entities = state.get("entities") or {}
    faq_hit = state.get("faq_hit")
    thresholds = (state.get("config") or {}).get("thresholds") or {}
    faq_direct = float(thresholds.get("faq_direct_answer", 0.86))

    suggestions = list(state.get("suggestions") or [])
    # FAQ 匹配（T2.11）：非转人工/问候时先查问法库；命中直接/建议均进入状态
    matcher = getattr(deps, "faq_matcher", None)
    if (
        faq_hit is None
        and matcher is not None
        and intent not in HANDOFF_INTENTS | SMALLTALK_INTENTS
    ):
        try:
            result = matcher.match(
                state.get("user_text") or "", state.get("reply_locale") or "en_US"
            )
            faq_hit = {
                "decision": result.decision,
                "faq_id": result.faq_id,
                "answer_md": result.answer_md,
                "locale": result.locale,
                "score": result.score,
                "question": next(
                    (s.question for s in result.suggestions if s.faq_id == result.faq_id), ""
                ),
            }
            suggestions = [
                {"faqId": s.faq_id, "question": s.question, "score": s.score}
                for s in result.suggestions
            ]
        except Exception as e:
            log.warning("faq match failed: %s", e)

    faq_hit = faq_hit or {}

    if intent in HANDOFF_INTENTS:
        route = "handoff"
    elif faq_hit.get("decision") == "direct" and float(faq_hit.get("score", 0)) >= faq_direct:
        route = "faq"
    elif intent in TOOL_INTENTS and entities.get("tracking_no"):
        route = "tool"
    elif intent in TOOL_INTENTS:
        # 操作型意图但缺运单号：先走 RAG 给出「如何查件」的指引（可引导用户补单号）
        route = "rag"
    elif intent in SMALLTALK_INTENTS:
        route = "smalltalk"
    else:
        route = "rag"

    return {
        "route": route,
        "faq_hit": faq_hit,
        "suggestions": suggestions,
        "stream_events": [
            *state.get("stream_events", []),
            {"event": "debug.route", "data": {"route": route, "faq": faq_hit.get("decision")}},
        ],
    }
