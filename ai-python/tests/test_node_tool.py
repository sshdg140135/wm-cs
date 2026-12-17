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

    async def chat(self, task: str, messages: list[dict], **kwargs) -> ChatResult:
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


async def test_tracking_status_calls_tool_and_explains() -> None:
    client = FakeToolClient([{"statusCode": "in_transit", "events": []}])
    out = await tool_subgraph.run(_state(), _deps(tool_client=client, gateway=FakeGateway()))
    assert client.calls[0]["tool"] == "track_shipment"
    assert client.calls[0]["params"] == {"tracking_no": "UAE1000000001"}
    assert out["answer"] == "Your parcel is in transit."
    assert out["citations"][0]["type"] == "tool"
    events = [e["event"] for e in out["stream_events"]]
    assert "tool.step" in events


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

    client = FakeToolClient([{"statusCode": "delivered", "status": "Delivered"}])
    out = await tool_subgraph.run(_state(), _deps(tool_client=client, gateway=BrokenGateway()))
    # 生成失败 → 工具结果直述（可读文本，不泄露原始 JSON）
    assert "Delivered" in out["answer"]
    assert not out["answer"].lstrip().startswith("{")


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
