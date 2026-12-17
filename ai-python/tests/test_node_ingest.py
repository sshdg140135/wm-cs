"""T2.8 验收：ingest 节点回复语言决议（2026-12-17 语种去实体化）与 PII 标记。"""

from app.graph.nodes.ingest import mark_pii, run
from app.graph.nodes.lang import detect_language, resolve_reply_lang


def test_detects_english_input() -> None:
    assert detect_language("Where is my parcel?") == "en"


def test_detects_arabic_input() -> None:
    assert detect_language("أين شحنتي؟") == "ar"


def test_arabic_with_embedded_english_still_ar() -> None:
    text = "أين شحنتي رقم UAE1000000001؟"
    assert detect_language(text) == "ar"


def test_detects_chinese_and_spanish() -> None:
    assert detect_language("你们上门取件怎么收费的") == "zh"
    assert detect_language("¿Cuánto cuesta la recogida del paquete?") == "es"


def test_ambiguous_text_has_no_signal() -> None:
    assert detect_language("   ") is None
    assert detect_language("12345") is None
    assert detect_language("😀👍") is None
    assert detect_language("UAE1000000001") is None


def test_resolve_uses_current_message_signal() -> None:
    state = {"user_text": "你们上门取件怎么收费的", "history": [], "reply_locale": "en_US"}
    assert resolve_reply_lang(state) == "zh"


def test_resolve_falls_back_to_latest_signaled_history_message() -> None:
    """用户第一句中文、第二句数字 → 用中文回复（不是 UI locale）。"""
    state = {
        "user_text": "12345",
        "history": [
            {"senderType": "user", "text": "hello"},
            {"senderType": "bot", "text": "Hi there"},
            {"senderType": "user", "text": "你们怎么收费"},
            {"senderType": "bot", "text": "按重量计费"},
        ],
        "reply_locale": "en_US",
    }
    assert resolve_reply_lang(state) == "zh"


def test_resolve_latest_message_wins() -> None:
    """第一句英文、第二句中文 → 用最新的中文回复。"""
    state = {
        "user_text": "你们上门取件怎么收费的",
        "history": [{"senderType": "user", "text": "hello"}],
        "reply_locale": "en_US",
    }
    assert resolve_reply_lang(state) == "zh"


def test_resolve_ui_locale_when_no_signal_anywhere() -> None:
    state = {
        "user_text": "12345",
        "history": [{"senderType": "user", "text": "456"}],
        "reply_locale": "ar_SA",
    }
    assert resolve_reply_lang(state) == "ar"


def test_mark_pii_extracts_tracking_no_and_masks_phone() -> None:
    result = mark_pii("My parcel UAE1000000001, call +971501234567")
    assert result["tracking_nos"] == ["UAE1000000001"]
    assert "+971501234567" in result["phones"]
    assert "+971501234567" not in result["masked_text"]
    assert "[PHONE]" in result["masked_text"]


def test_run_sets_language_and_entities() -> None:
    out = run(
        {
            "user_text": "Track UAE1000000001 please",
            "supported_locales": ["en_US", "ar_SA"],
            "slots": {"a": 1},
        },
        deps=None,
    )
    assert out["language"] == "en"
    assert out["reply_lang"] == "en"
    assert out["entities"]["tracking_no"] == "UAE1000000001"
    assert out["slots"] == {"a": 1}


def test_run_chinese_message_resolves_chinese_reply() -> None:
    out = run(
        {"user_text": "你们上门取件怎么收费的", "reply_locale": "en_US", "slots": {}},
        deps=None,
    )
    assert out["reply_lang"] == "zh"
