"""T2.8 验收：ingest 节点语言识别（en / ar）与 PII 标记。"""

from app.graph.nodes.ingest import detect_language, mark_pii, run


def test_detects_english_input() -> None:
    assert detect_language("Where is my parcel?") == "en_US"


def test_detects_arabic_input() -> None:
    assert detect_language("أين شحنتي؟") == "ar_SA"


def test_arabic_with_embedded_english_still_ar() -> None:
    text = "أين شحنتي رقم UAE1000000001؟"
    assert detect_language(text) == "ar_SA"


def test_empty_falls_back_to_first_supported() -> None:
    assert detect_language("   ", ["ar_SA", "en_US"]) == "ar_SA"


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
    assert out["language"] == "en_US"
    assert out["entities"]["tracking_no"] == "UAE1000000001"
    assert out["slots"] == {"a": 1}
