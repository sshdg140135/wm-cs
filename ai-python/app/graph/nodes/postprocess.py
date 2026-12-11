"""节点：postprocess（T2.14）：语言校验（≠ reply_locale 时翻译）、引用标注、运单号脱敏。"""

from __future__ import annotations

import logging
import re
from typing import Any

log = logging.getLogger("app.graph.postprocess")

_ARABIC_RE = re.compile(r"[؀-ۿ]")
_LATIN_RE = re.compile(r"[A-Za-z]")

# 运单号在回复中做部分脱敏：保留首尾便于用户核对
_TRACKING_RE = re.compile(r"\b([A-Z]{2,3}\d{9,12}[A-Z]{0,2})\b")


def detect_language(text: str) -> str:
    if not text.strip():
        return "en_US"
    return "ar_SA" if len(_ARABIC_RE.findall(text)) > len(_LATIN_RE.findall(text)) else "en_US"


def mask_tracking_no(text: str) -> str:
    def _mask(m: re.Match) -> str:
        value = m.group(1)
        if len(value) <= 6:
            return value
        return value[:4] + "*" * (len(value) - 6) + value[-2:]

    return _TRACKING_RE.sub(_mask, text)


async def run(state: dict, deps: Any) -> dict:
    answer = state.get("answer") or ""
    reply_locale = state.get("reply_locale") or "en_US"
    if not answer.strip():
        return {"stream_events": state.get("stream_events", [])}

    # 语言校验：输出语种与 reply_locale 不一致 → 翻译兜底
    actual = detect_language(answer)
    if actual != reply_locale:
        translator = getattr(deps, "translator", None)
        if translator is not None:
            try:
                answer = await translator.translate(
                    answer, target_locale=reply_locale, source_locale=actual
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
