import datetime

from app.deepseek import build_payload
from app.meta import latest_reminder


def test_latest_reminder_format():
    now = datetime.datetime(2026, 12, 23, 10, 0)
    # 2026-12-23 is a Wednesday
    assert latest_reminder(now) == "2026-12-23,星期三,,Web,中文"


def test_latest_reminder_precedes_user_message():
    msgs = [{"role": "user", "content": "hi"}]
    payload = build_payload(msgs, "deepseek-flash", False, False)
    assert payload["messages"][-2]["role"] == "latest_reminder"
    assert payload["messages"][-1]["role"] == "user"
    assert payload["messages"][-2]["content"].startswith("20")


def test_latest_reminder_does_not_duplicate_on_history():
    """Only the newest user turn carries a reminder; older turns must not."""
    msgs = [
        {"role": "user", "content": "old q"},
        {"role": "assistant", "content": "old a"},
        {"role": "user", "content": "new q"},
    ]
    payload = build_payload(msgs, "deepseek-flash", False, False)
    reminders = [m for m in payload["messages"] if m["role"] == "latest_reminder"]
    assert len(reminders) == 1
    assert payload["messages"][-1]["content"] == "new q"
