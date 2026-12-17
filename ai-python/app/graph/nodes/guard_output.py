"""节点：guard_output（T2.14）：合规话术检查（禁止承诺送达时间/赔付）+ 免责声明注入。

免责声明按回复语言选择（2026-12-17 语种去实体化：reply_lang 决定语言，UI locale 只兜底）。
"""

from __future__ import annotations

import re
from typing import Any

from app.graph.nodes.lang import lang_template

# 禁止承诺类表述（示例级；命中后软化）
_PROMISE_PATTERNS = [
    (re.compile(r"\bguarantee(d)?\b", re.I), "expect"),
    (re.compile(r"\b(we|i) will (deliver|refund|compensate) (by|on|within)\b", re.I), "we aim to"),
    (re.compile(r"(保证|一定)(会|能)?(送达|赔偿)"), "预计"),
]

_DISCLAIMER = {
    "en": "\n\nDelivery estimates are approximate and may change due to customs processing.",
    "ar": "\n\nتقديرات التسليم تقريبية وقد تتغير بسبب إجراءات التخليص الجمركي.",  # noqa: RUF001 - 阿拉伯语文案
}

# 免责声明只在这些话题上追加（时效 / 关税 / 赔付）
_TIMING_TOPIC_RE = re.compile(
    r"(deliver|eta|days?|arriv|送至|送达|天|duty|duties|customs|compensat|refund)", re.I
)


def soften_promises(text: str) -> str:
    for pattern, replacement in _PROMISE_PATTERNS:
        text = pattern.sub(replacement, text)
    return text


def run(state: dict, deps: Any) -> dict:
    answer = state.get("answer") or ""
    if not answer.strip():
        return {"stream_events": state.get("stream_events", [])}

    answer = soften_promises(answer)
    # 免责声明只加在有依据的回答上（RAG 按知识作答 / 工具结果）；问候、FAQ、兜底话术不加
    grounded = state.get("route") == "tool" or (
        state.get("route") == "rag" and state.get("groundedness") == 1.0
    )
    if grounded and _TIMING_TOPIC_RE.search(answer):
        disclaimer = lang_template(_DISCLAIMER, state)
        if disclaimer.strip() not in answer:
            answer = answer.rstrip() + disclaimer

    return {
        "answer": answer,
        "stream_events": [
            *state.get("stream_events", []),
            {"event": "debug.guard_output", "data": {}},
        ],
    }
