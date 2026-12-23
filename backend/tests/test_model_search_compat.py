import pytest

from app.deepseek import build_payload


def test_v4_pro_with_web_search_falls_back_to_flash():
    """Upstream rejects server-side tools on v4-pro; web search requires flash."""
    payload = build_payload([{"role": "user", "content": "hi"}], "deepseek-v4-pro", False, True)
    assert payload["tools"] == [{"type": "deepseek_web_search"}]
    assert payload["model"] == "deepseek-flash"


def test_v4_pro_without_web_search_keeps_v4_pro():
    payload = build_payload([{"role": "user", "content": "hi"}], "deepseek-v4-pro", True, False)
    assert payload["model"] == "deepseek-v4-pro"
    assert "tools" not in payload
