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
    """Map upstream chunks to our SSE events."""
    sources: list[dict] = []
    seen_urls: set[str] = set()
    async for chunk in chunks:
        choice = (chunk.get("choices") or [{}])[0]
        delta = choice.get("delta") or {}

        if delta.get("reasoning_content"):
            yield "reasoning", {"delta": delta["reasoning_content"]}

        tool_event = choice.get("server_tool_event") or {}
        if tool_event.get("type") in ("call_started", "call_completed"):
            yield "search", {"status": "searching"}
            for src in tool_event.get("sources") or []:
                _add_source(src, sources, seen_urls)

        if delta.get("content"):
            yield "content", {"delta": delta["content"]}

        for annotation in delta.get("annotations") or []:
            _add_source(annotation, sources, seen_urls)

    if sources:
        yield "search", {"sources": sources}


def _add_source(src: dict, sources: list[dict], seen: set[str]) -> None:
    url = src.get("url")
    if not url or url in seen:
        return
    seen.add(url)
    sources.append({"url": url, "title": src.get("title")})
