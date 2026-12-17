"""节点：postprocess（T2.14）：语言校验（≠ reply_lang 时翻译）、引用标注、运单号脱敏。

2026-12-17 语种去实体化：输出语言以实际文本识别为准（detect_language 返回语言码），
与 reply_lang 不一致才翻译；识别不出语言（数字/符号）视为一致。
"""

from __future__ import annotations

import logging
import re
from typing import Any

from app.graph.nodes.lang import detect_language

log = logging.getLogger("app.graph.postprocess")

# 运单号在回复中做部分脱敏：保留首尾便于用户核对
_TRACKING_RE = re.compile(r"\b([A-Z]{2,3}\d{9,12}[A-Z]{0,2})\b")


def mask_tracking_no(text: str) -> str:
    def _mask(m: re.Match) -> str:
        value = m.group(1)
        if len(value) <= 6:
            return value
        return value[:4] + "*" * (len(value) - 6) + value[-2:]

    return _TRACKING_RE.sub(_mask, text)


async def run(state: dict, deps: Any) -> dict:
    answer = state.get("answer") or ""
    reply_lang = state.get("reply_lang") or "en"
    if not answer.strip():
        return {"stream_events": state.get("stream_events", [])}

    # 语言校验：输出语言与 reply_lang 不一致 → 翻译兜底
    actual = detect_language(answer)
    if actual is not None and actual != reply_lang:
        translator = getattr(deps, "translator", None)
        if translator is not None:
            try:
                answer = await translator.translate(
                    answer, target_locale=reply_lang, source_locale=actual
                )
            except Exception as e:
                log.warning("postprocess translation failed: %s", e)

    answer = mask_tracking_no(answer)
    return {
        "answer": answer,
        "stream_events": [
            *state.get("stream_events", []),
            {"event": "debug.postprocess", "data": {}},
        ],
    }
