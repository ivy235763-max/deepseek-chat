import json
import logging
from collections.abc import AsyncIterator

import httpx

from .config import settings
from .meta import with_reminder

logger = logging.getLogger("deepseek")


def build_payload(
    messages: list[dict], model: str, thinking: bool, web_search: bool
) -> dict:
    # Upstream: server-side tools (deepseek_web_search) are unavailable on
    # deepseek-v4-pro; web search must run on deepseek-flash.
    if web_search and model == "deepseek-v4-pro":
        model = "deepseek-flash"
    payload: dict = {
        "model": model,
        # The API has no clock; tell the model today's date.
        "messages": with_reminder(messages),
        "stream": True,
    }
    # Upstream defaults to thinking ON, so "off" must be stated explicitly.
    if thinking:
        payload["thinking"] = {"type": "enabled"}
        payload["reasoning_effort"] = "high"
    else:
        payload["thinking"] = {"type": "disabled"}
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
            if response.status_code >= 400:
                body = await response.aread()
                logger.error("upstream %s: %s", response.status_code, body[:500])
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if not data or data == "[DONE]":
                    continue
                yield json.loads(data)


async def map_events(chunks: AsyncIterator[dict]) -> AsyncIterator[tuple[str, dict]]:
    """Map upstream chunks to our SSE events.

    Verified upstream shapes (deepseek-flash + deepseek_web_search):
      choice.server_tool_event = {"type": "step_reasoning_done"|"call_started"|"call_completed", ...}
      delta.server_tool_calls[].calls[].sources[] = {url, title, snippet}
      delta.annotations[] = {"type": "url_citation", "url_citation": {url, title, ...}}
    """
    sources: list[dict] = []
    seen_urls: set[str] = set()
    notified = False

    async for chunk in chunks:
        choice = (chunk.get("choices") or [{}])[0]
        delta = choice.get("delta") or {}

        if delta.get("reasoning_content"):
            yield "reasoning", {"delta": delta["reasoning_content"]}

        tool_event = choice.get("server_tool_event") or {}
        if tool_event.get("type"):
            if not notified:
                notified = True
                yield "search", {"status": "searching"}
            for src in tool_event.get("sources") or []:
                _add_source(src, sources, seen_urls)

        for step in delta.get("server_tool_calls") or []:
            for call in step.get("calls") or []:
                if not notified:
                    notified = True
                    yield "search", {"status": "searching"}
                for src in call.get("sources") or []:
                    _add_source(src, sources, seen_urls)

        if delta.get("content"):
            yield "content", {"delta": delta["content"]}

        for annotation in delta.get("annotations") or []:
            # Real shape nests the citation under url_citation.
            _add_source(annotation.get("url_citation") or annotation, sources, seen_urls)

    if sources:
        yield "search", {"sources": sources}


def _add_source(src: dict, sources: list[dict], seen: set[str]) -> None:
    url = src.get("url")
    if not url or url in seen:
        return
    seen.add(url)
    sources.append({"url": url, "title": src.get("title")})
