"""回复语言决议（2026-12-17 用户决策：语种去实体化）。

语义：
- UI locale（reply_locale / widget 语言选择器）只决定欢迎语，以及「用户消息无语言信号」时的兜底；
- 用户消息有语言信号 → 一律按用户最新一条消息的语言回复（中文/西语等任意语言，不再限于 en/ar）；
- 本轮无信号（数字、表情、纯运单号等）→ 沿用最近一条有信号的历史用户消息语言；
- 历史也无信号 → 回落 UI locale。

detect_language 返回 ISO 639-1 语言码（en/ar/zh/es/...）或 None（无信号）。
"""

from __future__ import annotations

import re
from typing import Any

# 文字系统 → 语言码：命中即视为有信号（写法/数字不构成信号）
_SCRIPTS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"[一-鿿㐀-䶿]"), "zh"),
    (re.compile(r"[؀-ۿݐ-ݿ]"), "ar"),
    (re.compile(r"[Ѐ-ӿ]"), "ru"),
    (re.compile(r"[぀-ヿ]"), "ja"),
    (re.compile(r"[가-힯]"), "ko"),
    (re.compile(r"[฀-๿]"), "th"),
    (re.compile(r"[א-ת]"), "he"),
    (re.compile(r"[ऀ-ॿ]"), "hi"),
    (re.compile(r"[Ͱ-Ͽ]"), "el"),
]

# 拉丁字母语言：按高频功能词计分，最高分胜出；全部为零 → 有拉丁字母时回落 en
_LATIN_HINTS: dict[str, tuple[str, ...]] = {
    "es": (
        "el",
        "la",
        "los",
        "las",
        "de",
        "del",
        "que",
        "es",
        "en",
        "por",
        "para",
        "con",
        "una",
        "un",
        "mi",
        "cuánto",
        "cuanto",
        "cómo",
        "como",
        "dónde",
        "donde",
        "paquete",
        "recogida",
        "envío",
        "envio",
    ),
    "fr": (
        "le",
        "la",
        "les",
        "des",
        "de",
        "du",
        "un",
        "une",
        "est",
        "que",
        "pour",
        "avec",
        "mon",
        "comment",
        "combien",
        "colis",
        "livraison",
        "enlèvement",
    ),
    "de": (
        "der",
        "die",
        "das",
        "und",
        "ist",
        "nicht",
        "ein",
        "eine",
        "mit",
        "für",
        "wie",
        "mein",
        "paket",
        "lieferung",
        "abholung",
        "kostet",
    ),
    "pt": (
        "o",
        "a",
        "os",
        "as",
        "de",
        "do",
        "da",
        "que",
        "e",
        "em",
        "para",
        "com",
        "um",
        "uma",
        "meu",
        "como",
        "quanto",
        "pacote",
        "entrega",
        "coleta",
    ),
    "it": (
        "il",
        "lo",
        "la",
        "gli",
        "le",
        "di",
        "del",
        "che",
        "è",
        "e",
        "per",
        "con",
        "un",
        "una",
        "mio",
        "come",
        "quanto",
        "pacco",
        "consegna",
        "ritiro",
    ),
}
_LATIN_RE = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ]")
_WORD_RE = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ]+")
# 运单号等「字母+数字」编码不构成语言信号（先剔除再识别）
_TRACKING_NO_RE = re.compile(r"\b[A-Z]{2,3}\d{9,12}[A-Z]{0,2}\b")


def detect_language(text: str) -> str | None:
    """识别消息语言（ISO 639-1）；无语言信号（空白/数字/符号/表情）返回 None。"""
    if not text or not text.strip():
        return None
    text = _TRACKING_NO_RE.sub(" ", text)
    for pattern, code in _SCRIPTS:
        if pattern.search(text):
            return code
    if not _LATIN_RE.search(text):
        return None
    words = [w.lower() for w in _WORD_RE.findall(text) if len(w) > 1]
    best_code, best_score = "en", 0
    # 英文本身的功能词也参与计分，避免 "the package" 之类被误判为其他语言
    en_hints = (
        "the",
        "is",
        "are",
        "my",
        "where",
        "how",
        "much",
        "does",
        "do",
        "you",
        "your",
        "and",
        "to",
        "of",
        "for",
        "with",
        "parcel",
        "package",
        "delivery",
        "pickup",
        "charge",
        "cost",
        "long",
        "time",
        "what",
        "can",
        "i",
    )
    for code, hints in _LATIN_HINTS.items():
        score = sum(1 for w in words if w in hints)
        if score > best_score:
            best_code, best_score = code, score
    en_score = sum(1 for w in words if w in en_hints)
    if en_score >= best_score or best_score < 2:
        # 英语功能词不落下风，或非英语证据太弱（单个巧合词）→ 判定英语
        best_code = "en"
    return best_code


def _locale_lang(locale: str | None) -> str:
    """UI locale（en_US / ar_SA）→ 语言码。"""
    return (locale or "en_US").split("_")[0].lower()


def lang_template(templates: dict[str, str], state: dict[str, Any]) -> str:
    """按回复语言取模板：精确语言 → 同语言系（en_* / ar_*）→ en → 字典第一个。"""
    lang = state.get("reply_lang") or _locale_lang(state.get("reply_locale"))
    if lang in templates:
        return templates[lang]
    for code, text in templates.items():
        if code.split("_")[0] == lang:
            return text
    return templates.get("en") or next(iter(templates.values()))


def resolve_reply_lang(state: dict[str, Any]) -> str:
    """本轮回复语言：本轮信号 > 最近历史用户消息信号 > UI locale。"""
    current = detect_language(state.get("user_text") or "")
    if current:
        return current
    for message in reversed(state.get("history") or []):
        if message.get("senderType") != "user":
            continue
        lang = detect_language(message.get("text") or "")
        if lang:
            return lang
    return _locale_lang(state.get("reply_locale"))


DISPLAY_NAMES: dict[str, str] = {
    "en": "English",
    "ar": "Arabic",
    "zh": "Simplified Chinese",
    "es": "Spanish",
    "fr": "French",
    "de": "German",
    "pt": "Portuguese",
    "it": "Italian",
    "ru": "Russian",
    "ja": "Japanese",
    "ko": "Korean",
    "th": "Thai",
    "he": "Hebrew",
    "hi": "Hindi",
    "el": "Greek",
}


def display_name(lang: str) -> str:
    """提示词里用的语言显示名；未知语言直接用码兜底。"""
    return DISPLAY_NAMES.get(lang, lang)
