"""节点：no_answer（T2.14，MVP 新增）：明确说明 + 2-3 个替代问法，不编造。"""

from __future__ import annotations

from typing import Any

from app.graph.nodes.lang import lang_template

_TEMPLATES = {
    "en": (
        "I couldn't find a reliable answer to that. You can try one of these instead:\n"
        "- Track my parcel\n- How long does delivery take?\n- What items cannot be shipped?"
    ),
    "ar": (
        "لم أتمكن من العثور على إجابة موثوقة لذلك. يمكنك تجربة أحد هذه الأسئلة:\n"
        "- تتبع شحنتي\n- كم يستغرق التسليم؟\n- ما العناصر التي لا يمكن شحنها؟"
    ),
}


def run(state: dict, deps: Any) -> dict:
    answer = lang_template(_TEMPLATES, state)
    # 有「猜你想问」时提示用户
    suggestions = state.get("suggestions") or []
    if suggestions:
        lines = "\n".join(f"- {s.get('question', '')}" for s in suggestions[:3])
        answer = answer + "\n\nDid you mean:\n" + lines
    return {
        "answer": answer,
        "citations": [],
        "stream_events": [
            *state.get("stream_events", []),
            {"event": "debug.no_answer", "data": {}},
        ],
    }
