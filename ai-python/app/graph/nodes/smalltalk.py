"""节点：smalltalk（T2.14）：问候/闲聊，小模型短回复（语言跟随 reply_lang）。"""

from __future__ import annotations

import logging
from typing import Any

from app.graph.nodes.lang import display_name, lang_template

log = logging.getLogger("app.graph.smalltalk")

_FALLBACK = {
    "en": (
        "Hi! I'm the logistics assistant. I can help with tracking, delivery time,"
        " customs or restricted items."
    ),
    "ar": (
        "مرحباً! أنا مساعد الشحن. يمكنني مساعدتك في التتبع ووقت التسليم"
        " والتخليص الجمركي والمواد المحظورة."
    ),
}


async def run(state: dict, deps: Any) -> dict:
    lang = state.get("reply_lang") or "en"
    gateway = getattr(deps, "gateway", None)
    answer = lang_template(_FALLBACK, state)

    if gateway is not None:
        messages = [
            {
                "role": "system",
                "content": f"You are a friendly logistics support bot. "
                f"Reply briefly in {display_name(lang)}. "
                "You can help with parcel tracking, delivery time, customs and restricted items.",
            },
            {"role": "user", "content": state.get("user_text") or ""},
        ]
        try:
            result = await gateway.chat(task="smalltalk", messages=messages)
            if result.text.strip():
                answer = result.text.strip()
        except Exception as e:
            log.warning("smalltalk generation failed: %s", e)

    return {
        "answer": answer,
        "citations": [],
        "stream_events": [
            *state.get("stream_events", []),
            {"event": "debug.smalltalk", "data": {}},
        ],
    }
