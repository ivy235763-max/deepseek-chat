"""User metadata marker for DeepSeek (see latest_reminder guide).

The API has no clock: without this, the model answers with its training-data
date. Format is `<date>,<weekday>,<location>,<platform>,<language>` and the
message must sit immediately before the user message it belongs to.
"""

import datetime

WEEKDAYS_ZH = ("星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日")


def latest_reminder(now: datetime.datetime | None = None) -> str:
    now = now or datetime.datetime.now()
    weekday = WEEKDAYS_ZH[now.weekday()]
    return f"{now:%Y-%m-%d},{weekday},,Web,中文"


def with_reminder(messages: list[dict], now: datetime.datetime | None = None) -> list[dict]:
    """Insert a reminder before the final user message only."""
    if not messages or messages[-1].get("role") != "user":
        return messages
    return [*messages[:-1], {"role": "latest_reminder", "content": latest_reminder(now)}, messages[-1]]
