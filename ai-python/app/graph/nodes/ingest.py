"""节点：ingest（T2.8）：语言识别（规则）+ PII 标记（运单号正则）。"""

from __future__ import annotations

import re
from typing import Any

# 运单号：2-3 位大写字母 + 9-12 位数字 + 可选 2 位后缀（方案 §8.3）
TRACKING_NO_RE = re.compile(r"\b[A-Z]{2,3}\d{9,12}[A-Z]{0,2}\b")
# 手机号（宽松国际格式），仅标记不外泄
PHONE_RE = re.compile(r"(?<!\d)(?:\+\d{1,3}[\s-]?)?\d{8,14}(?!\d)")

_ARABIC_RE = re.compile(r"[؀-ۿ]")
_LATIN_RE = re.compile(r"[A-Za-z]")


def detect_language(text: str, supported: list[str] | None = None) -> str:
    """规则识别：阿语字符占比高 → ar_SA；拉丁为主 → en_US；无法判断回落 supported[0]。"""
    if not text.strip():
        return (supported or ["en_US"])[0]
    arabic = len(_ARABIC_RE.findall(text))
    latin = len(_LATIN_RE.findall(text))
    if arabic > latin:
        return "ar_SA"
    if latin > 0:
        return "en_US"
    return (supported or ["en_US"])[0]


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
    language = detect_language(text, state.get("supported_locales"))
    entities: dict[str, Any] = dict(state.get("entities") or {})
    if pii["tracking_nos"]:
        entities.setdefault("tracking_no", pii["tracking_nos"][0])

    return {
        "language": language,
        "entities": entities,
        "slots": {**(state.get("slots") or {})},
        "stream_events": [
            *state.get("stream_events", []),
            {"event": "debug.ingest", "data": {"language": language}},
        ],
    }
