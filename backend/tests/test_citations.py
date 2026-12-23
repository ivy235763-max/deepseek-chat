async def _gen(chunks):
    for c in chunks:
        yield c


def _chunk(**delta):
    return {"choices": [{"delta": delta}]}


def test_nested_url_citation_annotations_are_parsed():
    import asyncio
    from app.deepseek import map_events

    chunk = _chunk(annotations=[
        {"type": "url_citation", "url_citation": {"url": "https://a", "title": "A", "start_index": 0, "end_index": 5}},
        {"type": "url_citation", "url_citation": {"url": "https://a", "title": "A", "start_index": 5, "end_index": 9}},
    ])

    async def run():
        return [e async for e in map_events(_gen([chunk, {"choices": [{"delta": {"content": "x"}, "finish_reason": "stop"}]}]))]

    out = asyncio.run(run())
    src = [d for e, d in out if e == "search" and "sources" in d]
    assert src == [{"sources": [{"url": "https://a", "title": "A"}]}]


def test_server_tool_calls_sources_are_parsed():
    import asyncio
    from app.deepseek import map_events

    stc = [{
        "index": 0,
        "calls": [{
            "index": 0, "type": "deepseek_web_search", "status": "completed",
            "action": {"type": "search", "queries": ["q"]},
            "sources": [
                {"type": "url", "url": "https://b", "title": "B", "snippet": "s"},
                {"type": "url", "url": "https://b", "title": "B dup"},
            ],
        }],
    }]

    async def run():
        return [e async for e in map_events(_gen([_chunk(server_tool_calls=stc)]))]

    out = asyncio.run(run())
    src = [d for e, d in out if e == "search" and "sources" in d]
    assert src == [{"sources": [{"url": "https://b", "title": "B"}]}]


def test_step_reasoning_done_marks_searching():
    import asyncio
    from app.deepseek import map_events

    chunks = [
        {"choices": [{"delta": {}, "server_tool_event": {"type": "step_reasoning_done", "step": 0}}]},
        {"choices": [{"delta": {"content": "答"}, "finish_reason": "stop"}]},
    ]

    async def run():
        return [e async for e in map_events(_gen(chunks))]

    out = asyncio.run(run())
    assert ("search", {"status": "searching"}) in out
