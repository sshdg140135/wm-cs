"""节点：faq_fast（T2.11）：FAQ 直答，不经过生成模型；答案语种 ≠ reply_locale 时走翻译。"""

from __future__ import annotations

import logging
from typing import Any

log = logging.getLogger("app.graph.faq_fast")


async def run(state: dict, deps: Any) -> dict:
    faq = state.get("faq_hit") or {}
    reply_locale = state.get("reply_locale") or "en_US"
    answer = faq.get("answer_md") or ""
    answer_locale = faq.get("locale") or reply_locale
    citations = []

    if answer and answer_locale != reply_locale:
        translator = getattr(deps, "translator", None)
        if translator is not None:
            try:
                answer = await translator.translate(
                    answer, target_locale=reply_locale, source_locale=answer_locale
                )
            except Exception as e:
                log.warning("faq answer translation failed: %s", e)

    faq_id = faq.get("faq_id")
    if faq_id:
        citations = [{"type": "faq", "faqId": faq_id, "question": faq.get("question", "")}]

    return {
        "answer": answer,
        "citations": citations,
        "stream_events": [
            *state.get("stream_events", []),
            {"event": "debug.faq_fast", "data": {"faq_id": faq_id}},
        ],
    }
