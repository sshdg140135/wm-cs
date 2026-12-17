"""节点：understand（T2.10）：结构化输出（intent / entities / sentiment），
解析失败重试 1 次降级 other。"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

log = logging.getLogger("app.graph.understand")

VALID_INTENTS = [
    "tracking_status",
    "delivery_estimate",
    "exception_status",
    "change_address",
    "reschedule_delivery",
    "return_to_sender",
    "pickup_request",
    "customs_duty",
    "shipping_cost",
    "prohibited_items",
    "lost_damaged",
    "complaint",
    "refund_compensation",
    "request_human",
    "greeting",
    "smalltalk",
    "other",
]

_SCHEMA_HINT = (
    "Return ONLY a JSON object with keys: intent (one of "
    + ", ".join(VALID_INTENTS)
    + "), entities (object, may include "
    "tracking_no/order_no/phone/address/date_range/service_type),"
    " sentiment (number from -1.0 to 1.0)."
)

# 规则快路：明显意图直接给出（省一次小模型调用；不确定时才问模型）
_GREETING_RE = re.compile(r"^\s*(hi|hello|hey|good (morning|afternoon|evening)|مرحبا|أهلا)\b", re.I)
_HUMAN_RE = re.compile(r"(human|agent|representative|人工|موظف|بشري)", re.I)
_SMALLTALK_RE = re.compile(r"(thank(s| you)|bye|شكرا|مع السلامة)", re.I)
# 含运单号的查件/时效问法：无需模型即可定 intent（无 key 环境也走通工具链）
_TRACKING_NO_RE = re.compile(r"\b[A-Z]{2,3}\d{9,12}[A-Z]{0,2}\b")
_ETA_HINT_RE = re.compile(r"(when|eta|how (long|many days)|arriv|كم يستغرق|متى|وقت التسليم)", re.I)


def _extract_json(text: str) -> dict[str, Any]:
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        raise ValueError("no json object in model output")
    return json.loads(match.group(0))


def _normalize(result: dict[str, Any]) -> dict[str, Any]:
    intent = str(result.get("intent") or "other")
    if intent not in VALID_INTENTS:
        intent = "other"
    raw_sentiment = result.get("sentiment", 0.0)
    try:
        sentiment = max(-1.0, min(1.0, float(raw_sentiment)))
    except (TypeError, ValueError):
        sentiment = 0.0
    entities = result.get("entities")
    if not isinstance(entities, dict):
        entities = {}
    return {"intent": intent, "entities": entities, "sentiment": sentiment}


def rule_intent(text: str) -> str | None:
    if _HUMAN_RE.search(text):
        return "request_human"
    if _GREETING_RE.match(text):
        return "greeting"
    if _SMALLTALK_RE.search(text):
        return "smalltalk"
    if _TRACKING_NO_RE.search(text):
        return "delivery_estimate" if _ETA_HINT_RE.search(text) else "tracking_status"
    return None


async def run(state: dict, deps: Any) -> dict:
    text = state.get("user_text") or ""
    guess = rule_intent(text)
    if guess is not None:
        return {
            "intent": guess,
            "sentiment": 0.0,
            "entities": state.get("entities") or {},
            "stream_events": [
                *state.get("stream_events", []),
                {"event": "debug.understand", "data": {"intent": guess, "rule": True}},
            ],
        }

    # FAQ 预检（T4.3 压测优化）：FAQ 直答不依赖意图；命中直答则跳过意图 LLM 调用
    # （网关每次意图分类 3s+，FAQ 命中路径首 token 从 3s+ 降到亚秒级）。
    # 结果放 state.faq_hit，route 节点直接复用，不重复匹配。
    matcher = getattr(deps, "faq_matcher", None)
    faq_probe: dict | None = None
    if matcher is not None:
        try:
            import asyncio

            result = await asyncio.to_thread(matcher.match, text)
            faq_probe = {
                "decision": result.decision,
                "faq_id": result.faq_id,
                "answer_md": result.answer_md,
                "locale": result.locale,
                "score": result.score,
                "question": "",
            }
            if result.decision == "direct":
                return {
                    "intent": "other",
                    "sentiment": 0.0,
                    "entities": state.get("entities") or {},
                    "faq_hit": faq_probe,
                    "suggestions": [
                        {"faqId": s.faq_id, "question": s.question, "score": s.score}
                        for s in result.suggestions
                    ],
                    "stream_events": [
                        *state.get("stream_events", []),
                        {
                            "event": "debug.understand",
                            "data": {"intent": "faq_direct", "rule": False, "faqShortcut": True},
                        },
                    ],
                }
        except Exception as e:
            log.warning("faq precheck failed: %s", e)

    gateway = getattr(deps, "gateway", None)
    intent, sentiment, entities = "other", 0.0, dict(state.get("entities") or {})
    if gateway is not None:
        messages = [
            {
                "role": "system",
                "content": "You are an intent classifier for a logistics bot. " + _SCHEMA_HINT,
            },
            {"role": "user", "content": text},
        ]
        for attempt in range(2):  # 解析失败重试 1 次
            try:
                result = await gateway.chat(task="intent", messages=messages)
                parsed = _normalize(_extract_json(result.text))
                intent = parsed["intent"]
                sentiment = parsed["sentiment"]
                entities.update(parsed["entities"])
                break
            except Exception as e:
                log.warning("understand attempt %d failed: %s", attempt + 1, e)
                if attempt == 1:
                    intent = "other"

    return {
        "intent": intent,
        "sentiment": sentiment,
        "entities": entities,
        # FAQ 预检结果（含 miss/suggest）回写，route 节点不再重复匹配
        **({"faq_hit": faq_probe} if faq_probe is not None else {}),
        "stream_events": [
            *state.get("stream_events", []),
            {"event": "debug.understand", "data": {"intent": intent, "rule": False}},
        ],
    }
