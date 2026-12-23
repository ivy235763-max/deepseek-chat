from app.deepseek import build_payload


def test_thinking_off_is_explicitly_disabled():
    """Upstream defaults to thinking ON, so 'off' must send disabled."""
    payload = build_payload([{"role": "user", "content": "hi"}], "deepseek-flash", False, False)
    assert payload["thinking"] == {"type": "disabled"}
    assert "reasoning_effort" not in payload


def test_thinking_on_is_enabled_with_effort():
    payload = build_payload([{"role": "user", "content": "hi"}], "deepseek-flash", True, False)
    assert payload["thinking"] == {"type": "enabled"}
    assert payload["reasoning_effort"] == "high"
