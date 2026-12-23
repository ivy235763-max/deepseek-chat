import json
from collections.abc import AsyncIterator

import httpx

from .config import settings


def build_payload(
    messages: list[dict], model: str, thinking: bool, web_search: bool
) -> dict:
    payload: dict = {"model": model, "messages": messages, "stream": True}
    if thinking:
        payload["thinking"] = {"type": "enabled"}
        payload["reasoning_effort"] = "high"
    if web_search:
        payload["tools"] = [{"type": "deepseek_web_search"}]
    return payload


async def stream_upstream(payload: dict) -> AsyncIterator[dict]:
    """Yield each upstream SSE chunk as a parsed dict. Patch point for tests."""
    headers = {
        "Authorization": f"Bearer {settings.deepseek_api_key}",
        "Content-Type": "application/json",
    }
    timeout = httpx.Timeout(connect=10.0, read=300.0, write=30.0, pool=10.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        async with client.stream(
            "POST", f"{settings.deepseek_base_url}/chat/completions",
            headers=headers, json=payload,
        ) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if not data or data == "[DONE]":
                    continue
                yield json.loads(data)


async def map_events(chunks: AsyncIterator[dict]) -> AsyncIterator[tuple[str, dict]]:
    """Map upstream chunks to our SSE events. Extended in Task 6 for search."""
    async for chunk in chunks:
        choice = (chunk.get("choices") or [{}])[0]
        delta = choice.get("delta") or {}
        if delta.get("reasoning_content"):
            yield "reasoning", {"delta": delta["reasoning_content"]}
        if delta.get("content"):
            yield "content", {"delta": delta["content"]}
