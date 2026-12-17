"""节点：tool_subgraph（T2.13 配套）：调 Java 工具运行时 → 大模型解释 → 失败降级 no_answer。"""

from __future__ import annotations

import logging
from typing import Any

from app.graph.nodes.lang import display_name, lang_template

log = logging.getLogger("app.graph.tool_subgraph")

_TOOL_BY_INTENT = {
    "tracking_status": "track_shipment",
    "exception_status": "track_shipment",  # 先查件，异常信息在结果里
    "delivery_estimate": "estimate_delivery",
}

_TOOL_SYSTEM = """You are a logistics support assistant. Explain the tool result to the user
in {language}. Be precise and do not invent facts beyond the tool data. For exceptions,
explain the likely cause and 2-3 actionable next steps. Keep it concise.
If the tool data says "found": false, tell the user politely that no parcel was found for
that tracking number and ask them to double-check the number (do not present it as a
system error).
"""

_DESCRIBE = {
    "en": "Status: {status}. Estimated delivery: {eta}.",
    "ar": "الحالة: {status}. التسليم المتوقع: {eta}.",
}

# 查无运单的兜底话术（无 LLM / 生成失败时用）
_NOT_FOUND = {
    "en": "We couldn't find a parcel with tracking number {no}. "
    "Please double-check the number and try again.",
    "zh": "我们没有查到运单号 {no} 对应的包裹，请核对运单号后再试。",
    "ar": "لم نعثر على شحنة برقم التتبع {no}. يرجى التحقق من الرقم والمحاولة مرة أخرى.",
}


def _describe(result: dict[str, Any], state: dict[str, Any]) -> str:
    import json

    lang = state.get("reply_lang") or "en"
    if not isinstance(result, dict):
        return json.dumps(result, ensure_ascii=False, default=str)
    if result.get("found") is False:
        # 查无运单：正常结果，话术说明运单不存在（LLM 不可用时的兜底）
        return lang_template(_NOT_FOUND, state).format(no=result.get("trackingNo") or "—")
    status = result.get("status") or result.get("statusCode") or ""
    if result.get("minDays") is not None:
        text = f"{result.get('minDays')}-{result.get('maxDays')} days"
        return f"Estimated delivery: {text}." if lang != "ar" else f"التسليم المتوقع: {text}."
    if not status:
        return json.dumps(result, ensure_ascii=False, default=str)
    template = lang_template(_DESCRIBE, state)
    return template.format(status=status, eta=result.get("estimatedDelivery") or "—")


async def run(state: dict, deps: Any) -> dict:
    intent = state.get("intent") or ""
    entities = state.get("entities") or {}
    lang = state.get("reply_lang") or "en"
    tool_code = _TOOL_BY_INTENT.get(intent)
    tool_client = getattr(deps, "tool_client", None)
    gateway = getattr(deps, "gateway", None)

    tracking_no = entities.get("tracking_no")
    params: dict[str, Any] = {}
    if tool_code == "track_shipment" or tool_code == "estimate_delivery":
        params["tracking_no"] = tracking_no
    if tool_code is None:
        tool_code = "track_shipment"
        params["tracking_no"] = tracking_no

    tool_calls: list[dict] = []
    result: dict[str, Any] | None = None
    if tool_client is not None:
        for attempt in range(2):  # 工具失败重试 1 次（方案 §8.3）
            try:
                result = await tool_client.invoke(tool_code, params, trace_id=state.get("trace_id"))
                tool_calls.append({"name": tool_code, "params": params, "result": result})
                break
            except Exception as e:
                log.warning("tool %s attempt %d failed: %s", tool_code, attempt + 1, e)
                tool_calls.append({"name": tool_code, "params": params, "error": str(e)})

    if result is None:
        return {
            "tool_calls": tool_calls,
            "answer": "",
            "groundedness": 0.0,
            "stream_events": [
                *state.get("stream_events", []),
                {"event": "tool.step", "data": {"name": tool_code, "status": "failed"}},
            ],
        }

    answer = ""
    import json

    if gateway is not None:
        messages = [
            {"role": "system", "content": _TOOL_SYSTEM.format(language=display_name(lang))},
            {
                "role": "user",
                "content": f"User question: {state.get('user_text')}\nTool result: "
                + json.dumps(result, ensure_ascii=False, default=str),
            },
        ]
        try:
            chat_result = await gateway.chat(task="tool_answer", messages=messages)
            answer = chat_result.text
        except Exception as e:
            log.warning("tool answer generation failed: %s", e)
    if not answer:
        # 无 LLM（本地联调）或生成失败：用工具结果直述兜底（附状态与预计送达）
        answer = _describe(result, state)

    # 查件富卡片（T3.6）：结构化结果随 message.completed.card 下发，Widget 渲染轨迹时间线
    card: dict[str, Any] | None = None
    if tool_code == "track_shipment" and isinstance(result, dict) and result.get("statusCode"):
        card = {
            "type": "tracking",
            "trackingNo": result.get("trackingNo") or tracking_no,
            "statusCode": result.get("statusCode"),
            "status": result.get("status"),
            "estimatedDelivery": result.get("estimatedDelivery"),
            "events": result.get("events") or [],
            "exception": result.get("exception"),
        }

    return {
        "tool_calls": tool_calls,
        "answer": answer,
        "citations": [{"type": "tool", "name": tool_code}],
        "card": card,
        "stream_events": [
            *state.get("stream_events", []),
            {"event": "tool.step", "data": {"name": tool_code, "status": "done"}},
        ],
    }
