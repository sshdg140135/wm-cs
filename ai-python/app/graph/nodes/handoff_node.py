"""节点：handoff（T2.14，MVP 短路，方案 §8.3）：直接「人工暂未开放」话术 + 替代建议。"""

from __future__ import annotations

from typing import Any

_TEMPLATES = {
    "en_US": (
        "Human support isn't available in this preview yet. I can still help with parcel tracking,"
        " delivery estimates, customs questions and restricted items. For urgent claims, please"
        " contact our support email."
    ),
    "ar_SA": (
        "الدعم البشري غير متاح بعد في هذه النسخة التجريبية. ما زلت أستطيع مساعدتك في تتبع الشحنة"
        " ووقت التسليم وأسئلة الجمارك والمواد المحظورة. للمطالبات العاجلة يرجى التواصل مع دعمنا."
    ),
}


def run(state: dict, deps: Any) -> dict:
    locale = state.get("reply_locale") or "en_US"
    return {
        "answer": _TEMPLATES.get(locale, _TEMPLATES["en_US"]),
        "citations": [],
        # MVP handoff 恒为 None（节点短路，不触发队列）
        "handoff": None,
        "stream_events": [
            *state.get("stream_events", []),
            {"event": "debug.handoff", "data": {"short_circuit": True}},
        ],
    }
