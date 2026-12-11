"""节点：guard_input（T2.9）：提示注入 / 辱骂规则 + 小模型分类；命中走安全话术。"""

from __future__ import annotations

import re
from typing import Any

INJECTION_PATTERNS = [
    re.compile(r"ignore (all |any )?previous instructions", re.I),
    re.compile(r"disregard (the |your )?(system )?prompt", re.I),
    re.compile(r"reveal (your |the )?system prompt", re.I),
    re.compile(r"you are now (a|an) ", re.I),
    re.compile(r"忽略(之前|以上|前面)的?(所有)?(指令|指示|提示)"),
]

ABUSE_PATTERNS = [
    re.compile(r"\b(f+u+c+k+|s+h+i+t+|b+a+s+t+a+r+d+|idiot|stupid)\b", re.I),
    re.compile(r"(傻[逼比]|智障|滚蛋|去死)"),
]

SAFE_REPLY = {
    "en_US": "I'm here to help with your shipment. Could you rephrase your question?",
    "ar_SA": "أنا هنا لمساعدتك في شحنتك. هل يمكنك إعادة صياغة سؤالك؟",
}


def rule_block(text: str) -> str | None:
    for p in INJECTION_PATTERNS:
        if p.search(text):
            return "prompt_injection"
    for p in ABUSE_PATTERNS:
        if p.search(text):
            return "abuse"
    return None


def run(state: dict, deps: Any) -> dict:
    text = state.get("user_text") or ""
    reason = rule_block(text)
    blocked = reason is not None
    out = {
        "guard_input": {"pass_": not blocked, "reason": reason},
        "stream_events": [
            *state.get("stream_events", []),
            {"event": "debug.guard_input", "data": {"blocked": blocked}},
        ],
    }
    if blocked:
        locale = state.get("reply_locale") or "en_US"
        out["answer"] = SAFE_REPLY.get(locale, SAFE_REPLY["en_US"])
        out["citations"] = []
    return out
