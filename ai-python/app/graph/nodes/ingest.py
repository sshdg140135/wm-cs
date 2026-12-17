"""节点：ingest（T2.8）：回复语言决议（规则）+ PII 标记（运单号正则）。

2026-12-17 语种去实体化（用户决策）：消息语言决定回复语言（语言码），
无语言信号时沿用最近历史用户消息，再回落 UI locale（见 lang.py）。
"""

from __future__ import annotations

import re
from typing import Any

from app.graph.nodes.lang import _locale_lang, detect_language, resolve_reply_lang

# 运单号：2-3 位大写字母 + 9-12 位数字 + 可选 2 位后缀（方案 §8.3）
TRACKING_NO_RE = re.compile(r"\b[A-Z]{2,3}\d{9,12}[A-Z]{0,2}\b")
# 手机号（宽松国际格式），仅标记不外泄
PHONE_RE = re.compile(r"(?<!\d)(?:\+\d{1,3}[\s-]?)?\d{8,14}(?!\d)")


def mark_pii(text: str) -> dict[str, Any]:
    """识别但脱敏：返回 {tracking_nos, phones, masked_text}。运单号保留（工具需要），手机号脱敏。"""
    tracking = TRACKING_NO_RE.findall(text)
    phones = PHONE_RE.findall(text)
    masked = text
    for phone in phones:
        masked = masked.replace(phone, "[PHONE]")
    return {"tracking_nos": tracking, "phones": phones, "masked_text": masked}


def run(state: dict, deps: Any) -> dict:
    text = state.get("user_text") or ""
    pii = mark_pii(text)
    reply_lang = resolve_reply_lang(state)
    language = detect_language(text) or reply_lang
    entities: dict[str, Any] = dict(state.get("entities") or {})
    if pii["tracking_nos"]:
        entities.setdefault("tracking_no", pii["tracking_nos"][0])

    return {
        "language": language,
        "reply_lang": reply_lang,
        "entities": entities,
        "slots": {**(state.get("slots") or {})},
        "stream_events": [
            *state.get("stream_events", []),
            {
                "event": "debug.ingest",
                "data": {
                    "language": language,
                    "reply_lang": reply_lang,
                    "ui_locale": _locale_lang(state.get("reply_locale")),
                },
            },
        ],
    }
