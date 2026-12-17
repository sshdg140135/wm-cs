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


# 状态码 → 本地化话术（卡片路径无 LLM 时的直述；英文状态码对用户不友好，T4.3）
_STATUS_TEXT = {
    "customs_hold": {
        "en": "Your parcel is held by customs. Please provide the commercial invoice "
        "so clearance can proceed.",
        "ar": "شحنتك محتجزة لدى الجمارك حالياً. يرجى تقديم الفاتورة التجارية لإتمام التخليص.",
        "zh": "您的包裹目前被海关扣留，请提供商业发票以完成清关。",
    },
    "delivery_failed": {
        "en": "Delivery was attempted but failed. Please check the exception details "
        "and reschedule.",
        "ar": "تعذر تسليم الشحنة. يرجى مراجعة تفاصيل الاستثناء وإعادة جدولة التسليم.",
        "zh": "派送失败，请查看异常详情并重新安排派送。",
    },
    "out_for_delivery": {
        "en": "Your parcel is out for delivery and should arrive soon.",
        "ar": "شحنتك قيد التوصيل ومن المتوقع وصولها قريباً.",
        "zh": "您的包裹正在派送中，即将送达。",
    },
    "delivered": {
        "en": "Your parcel has been delivered.",
        "ar": "تم تسليم شحنتك.",
        "zh": "您的包裹已签收。",
    },
    "in_transit": {
        "en": "Your parcel is in transit.",
        "ar": "شحنتك قيد النقل.",
        "zh": "您的包裹在运输途中。",
    },
    "lost": {
        "en": "This parcel appears to be lost. Our team will contact you about compensation.",
        "ar": "يبدو أن الشحنة مفقودة. سيتواصل معك فريقنا بشأن التعويض.",
        "zh": "包裹疑似丢失，我们会尽快联系您处理赔付。",
    },
}


def _describe(result: dict[str, Any], state: dict[str, Any]) -> str:
    import json

    if not isinstance(result, dict):
        return json.dumps(result, ensure_ascii=False, default=str)
    if result.get("found") is False:
        # 查无运单：正常结果，话术说明运单不存在（LLM 不可用时的兜底）
        return lang_template(_NOT_FOUND, state).format(no=result.get("trackingNo") or "—")
    status = result.get("status") or result.get("statusCode") or ""
    if result.get("minDays") is not None:
        text = f"{result.get('minDays')}-{result.get('maxDays')} days"
        eta_lang = state.get("reply_lang") or "en"
        return f"Estimated delivery: {text}." if eta_lang != "ar" else f"التسليم المتوقع: {text}."
    if not status:
        return json.dumps(result, ensure_ascii=False, default=str)
    # 已知状态码：本地化直述；未知状态码回落通用模板
    code = result.get("statusCode") or ""
    known = _STATUS_TEXT.get(code)
    if known:
        answer = lang_template(known, state)
        eta = result.get("estimatedDelivery")
        if eta and code != "delivered":
            eta_line = {"ar": f"التسليم المتوقع: {eta}.", "zh": f"预计送达：{eta}。"}.get(
                state.get("reply_lang") or "", f"Estimated delivery: {eta}."
            )
            answer = f"{answer}\n{eta_line}"
        return answer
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

    # 有卡片时不再调 LLM：卡片（轨迹/状态/ETA/异常）已完整呈现，LLM 解释属重复且把
    # 每回合首 token 拖到网关延迟量级（T4.3 压测：tool_answer 860 次，均值 3.4s）。
    # LLM 仅用于无卡片的工具（时效估算）或卡片缺失状态的边界场景。
    if gateway is not None and card is None:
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
        # 无 LLM（本地联调 / 卡片路径）或生成失败：用工具结果直述兜底（附状态与预计送达）
        answer = _describe(result, state)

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
