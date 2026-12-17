"""T2.13 验收（Python 侧）：tool_subgraph 调 Java 工具、失败重试 1 次后降级、tool.step 事件。"""

from app.graph.nodes import tool_subgraph
from app.llm.providers.base import ChatResult


class FakeToolClient:
    def __init__(self, results: list[dict | Exception]) -> None:
        self.results = list(results)
        self.calls: list[dict] = []

    async def invoke(self, tool_code: str, params: dict, trace_id: str | None = None) -> dict:
        self.calls.append({"tool": tool_code, "params": params, "trace_id": trace_id})
        value = self.results.pop(0)
        if isinstance(value, Exception):
            raise value
        return value


class FakeGateway:
    def __init__(self, text: str = "Your parcel is in transit.") -> None:
        self.text = text
        self.messages: list[dict] = []

    async def chat(self, task: str, messages: list[dict], **kwargs) -> ChatResult:
        self.messages = messages
        return ChatResult(text=self.text, model="m")


def _deps(**over) -> object:
    base = {"tool_client": None, "gateway": None}
    base.update(over)
    return type("D", (), base)()


def _state(**over) -> dict:
    state = {
        "intent": "tracking_status",
        "entities": {"tracking_no": "UAE1000000001"},
        "user_text": "where is my parcel UAE1000000001",
        "reply_locale": "en_US",
        "reply_lang": "en",
        "trace_id": "t" * 32,
        "stream_events": [],
    }
    state.update(over)
    return state


async def test_tracking_status_calls_tool_and_card_skips_llm() -> None:
    # 有查件卡片时不再调 LLM 解释（T4.3：卡片自含轨迹/状态，LLM 解释是重复的网关延迟）
    client = FakeToolClient([{"statusCode": "in_transit", "events": []}])
    gateway = FakeGateway()
    out = await tool_subgraph.run(_state(), _deps(tool_client=client, gateway=gateway))
    assert client.calls[0]["tool"] == "track_shipment"
    assert client.calls[0]["params"] == {"tracking_no": "UAE1000000001"}
    assert gateway.messages == []  # LLM 未被调用
    assert out["answer"]  # 工具结果直述
    assert out["card"]["statusCode"] == "in_transit"
    assert out["citations"][0]["type"] == "tool"
    events = [e["event"] for e in out["stream_events"]]
    assert "tool.step" in events


async def test_tool_without_card_uses_llm_explanation() -> None:
    # 无卡片的工具（时效估算）仍由 LLM 组织话术
    client = FakeToolClient([{"minDays": 3, "maxDays": 5}])
    gateway = FakeGateway("It usually takes 3-5 days.")
    out = await tool_subgraph.run(
        _state(intent="delivery_estimate"), _deps(tool_client=client, gateway=gateway)
    )
    assert client.calls[0]["tool"] == "estimate_delivery"
    assert gateway.messages  # LLM 参与了组织
    assert out["answer"] == "It usually takes 3-5 days."
    assert out.get("card") is None


async def test_delivery_estimate_maps_to_estimate_tool() -> None:
    client = FakeToolClient([{"minDays": 3, "maxDays": 5}])
    await tool_subgraph.run(
        _state(intent="delivery_estimate"), _deps(tool_client=client, gateway=FakeGateway())
    )
    assert client.calls[0]["tool"] == "estimate_delivery"


async def test_tool_failure_retries_once() -> None:
    client = FakeToolClient([RuntimeError("tool timeout"), {"statusCode": "in_transit"}])
    out = await tool_subgraph.run(_state(), _deps(tool_client=client, gateway=FakeGateway()))
    assert len(client.calls) == 2
    assert out["answer"]


async def test_tool_failure_twice_degrades_to_no_answer() -> None:
    client = FakeToolClient([RuntimeError("down"), RuntimeError("down")])
    out = await tool_subgraph.run(_state(), _deps(tool_client=client, gateway=FakeGateway()))
    assert out["answer"] == ""
    assert out["groundedness"] == 0.0
    failed = [
        e
        for e in out["stream_events"]
        if e["event"] == "tool.step" and e["data"]["status"] == "failed"
    ]
    assert failed


async def test_llm_explanation_failure_falls_back_to_tool_description() -> None:
    class BrokenGateway:
        async def chat(self, task: str, messages: list[dict], **kwargs) -> ChatResult:
            raise RuntimeError("llm down")

    # 无卡片、无 LLM：未知状态码回落通用模板直述（不泄露原始 JSON）
    client = FakeToolClient([{"statusCode": "customs_inspection", "status": "Customs inspection"}])
    out = await tool_subgraph.run(
        _state(intent="exception_status", entities={}),
        _deps(tool_client=client, gateway=BrokenGateway()),
    )
    assert "Customs inspection" in out["answer"]
    assert not out["answer"].lstrip().startswith("{")


async def test_known_status_uses_localized_text_without_llm() -> None:
    # delivered 等已知状态码：本地化直述（无 LLM，也无原始英文字段）
    client = FakeToolClient([{"statusCode": "delivered", "status": "Delivered"}])
    out = await tool_subgraph.run(_state(), _deps(tool_client=client, gateway=None))
    assert out["answer"] == "Your parcel has been delivered."
    assert out["card"]["statusCode"] == "delivered"


async def test_tracking_card_is_attached_for_track_shipment() -> None:
    client = FakeToolClient(
        [
            {
                "trackingNo": "UAE1000000002",
                "statusCode": "customs_hold",
                "status": "Held by customs",
                "estimatedDelivery": "2026-12-16",
                "events": [{"time": "2026-12-08T00:00:00Z", "location": "Riyadh", "desc": "Held"}],
                "exception": {"type": "customs_hold", "desc": "Held by customs"},
            }
        ]
    )
    out = await tool_subgraph.run(_state(), _deps(tool_client=client, gateway=FakeGateway()))
    assert out["card"]["type"] == "tracking"
    assert out["card"]["trackingNo"] == "UAE1000000002"
    assert out["card"]["exception"]["type"] == "customs_hold"


# ---------- 运单不存在（2026-12-17 用户决策：正常结果，话术交给 LLM）----------


async def test_not_found_result_goes_to_llm_for_wording() -> None:
    """查无运单是正常结果：数据原样交给 LLM 组织话术，不算失败、不重试、不出卡片。"""
    gateway = FakeGateway("We couldn't find a parcel with that tracking number.")
    client = FakeToolClient([{"found": False, "trackingNo": "UAE9999999999"}])
    out = await tool_subgraph.run(_state(), _deps(tool_client=client, gateway=gateway))
    assert len(client.calls) == 1  # 不重试
    assert out["answer"] == "We couldn't find a parcel with that tracking number."
    assert "card" not in out or out.get("card") is None
    done = [
        e
        for e in out["stream_events"]
        if e["event"] == "tool.step" and e["data"]["status"] == "done"
    ]
    assert done, "not-found 是正常完成，不是 failed"
    # LLM 必须能看到 notFound 标记，才能按"运单不存在"作答
    sent = gateway.messages[-1]["content"]
    assert "found" in sent and "false" in sent


async def test_not_found_without_llm_uses_template() -> None:
    """无 LLM 时用兜底模板说明运单不存在（按回复语言）。"""
    client = FakeToolClient([{"found": False, "trackingNo": "12345"}])
    out = await tool_subgraph.run(_state(), _deps(tool_client=client, gateway=None))
    assert "UAE1000000001" not in out["answer"]
    assert "12345" in out["answer"]


async def test_not_found_template_arabic() -> None:
    client = FakeToolClient([{"found": False, "trackingNo": "12345"}])
    out = await tool_subgraph.run(_state(reply_lang="ar"), _deps(tool_client=client, gateway=None))
    assert "12345" in out["answer"]
    assert any("؀" <= ch <= "ۿ" for ch in out["answer"])


async def test_estimate_without_tracking_no_keeps_generic_default() -> None:
    """时效询问没给运单号：仍返回通用 3-5 天估算（Java 侧行为），不当作查无。"""
    client = FakeToolClient([{"minDays": 3, "maxDays": 5}])
    out = await tool_subgraph.run(
        _state(intent="delivery_estimate", entities={}),
        _deps(tool_client=client, gateway=None),
    )
    assert "3" in out["answer"] and "5" in out["answer"]
    assert out.get("card") is None
