"""节点：faq_fast（T2.11）：FAQ 直答，不经过生成模型；答案语言 ≠ 回复语言时走翻译。

2026-12-17 语种去实体化：FAQ 匹配不再按 locale 过滤；是否翻译按「内容语言 vs reply_lang」判断。
"""

from __future__ import annotations

import logging
from typing import Any

from app.graph.nodes.lang import detect_language

log = logging.getLogger("app.graph.faq_fast")


async def run(state: dict, deps: Any) -> dict:
    faq = state.get("faq_hit") or {}
    reply_lang = state.get("reply_lang") or "en"
    answer = faq.get("answer_md") or ""
    # 内容语言以实际文本识别为准（存储的 locale 只是标签）；识别不出语言视为同语言
    content_lang = detect_language(answer) or reply_lang
    citations = []

    if answer and content_lang != reply_lang:
        translator = getattr(deps, "translator", None)
        if translator is not None:
            try:
                answer = await translator.translate(
                    answer, target_locale=reply_lang, source_locale=content_lang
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
