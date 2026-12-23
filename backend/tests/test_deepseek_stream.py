import httpx
import pytest
from httpx import ASGITransport, AsyncClient

from app import deepseek
from app.deepseek import build_payload, map_events
from app.main import app


def test_build_payload_enables_thinking_and_effort():
    payload = build_payload([{"role": "user", "content": "hi"}], "deepseek-flash", True, False)
    assert payload["thinking"] == {"type": "enabled"}
    assert payload["reasoning_effort"] == "high"
    assert payload["model"] == "deepseek-flash"
    assert payload["stream"] is True


def test_build_payload_adds_web_search_tool():
    payload = build_payload([{"role": "user", "content": "hi"}], "deepseek-flash", False, True)
    assert payload["tools"] == [{"type": "deepseek_web_search"}]
    assert payload["thinking"] == {"type": "disabled"}
    assert payload["model"] == "deepseek-flash"


async def test_map_events_splits_reasoning_and_content():
    async def chunks():
        yield {"choices": [{"delta": {"reasoning_content": "想"}}]}
        yield {"choices": [{"delta": {"content": "你"}}]}
        yield {"choices": [{"delta": {"content": "好"}, "finish_reason": "stop"}]}

    out = [e async for e in map_events(chunks())]
    assert out == [
        ("reasoning", {"delta": "想"}),
        ("content", {"delta": "你"}),
        ("content", {"delta": "好"}),
    ]


async def test_map_events_emits_search_status_on_call_started():
    async def chunks():
        yield {"choices": [{"delta": {}, "server_tool_event": {"type": "call_started", "step": 1, "call": {"action": "search"}}}]}
        yield {"choices": [{"delta": {"content": "答"}, "finish_reason": "stop"}]}

    out = [e async for e in map_events(chunks())]
    assert ("search", {"status": "searching"}) in out


async def test_map_events_emits_deduped_sources_from_annotations():
    async def chunks():
        yield {
            "choices": [
                {
                    "delta": {
                        "content": "答",
                        "annotations": [
                            {"url": "https://a.example", "title": "A"},
                            {"url": "https://a.example", "title": "A again"},
                        ],
                    },
                    "finish_reason": "stop",
                }
            ]
        }

    out = [e async for e in map_events(chunks())]
    sources_events = [d for e, d in out if e == "search" and "sources" in d]
    assert sources_events == [{"sources": [{"url": "https://a.example", "title": "A"}]}]


async def test_chat_saves_reasoning(client, monkeypatch):
    async def fake_stream(payload):
        yield {"choices": [{"delta": {"reasoning_content": "先想"}}]}
        yield {"choices": [{"delta": {"content": "答案"}, "finish_reason": "stop"}]}

    monkeypatch.setattr(deepseek, "stream_upstream", fake_stream)
    h, cid = await _setup_chat(client)
    r = await client.post(
        f"/api/conversations/{cid}/chat",
        json={"content": "问", "thinking": True},
        headers=h,
    )
    assert "event: reasoning" in r.text
    msgs = (await client.get(f"/api/conversations/{cid}/messages", headers=h)).json()
    assert msgs[1]["reasoning"] == "先想"


async def test_chat_passes_web_search_tool(client, monkeypatch):
    captured = {}

    async def fake_stream(payload):
        captured.update(payload)
        yield {"choices": [{"delta": {"content": "答"}, "finish_reason": "stop"}]}

    monkeypatch.setattr(deepseek, "stream_upstream", fake_stream)
    h, cid = await _setup_chat(client)
    await client.post(
        f"/api/conversations/{cid}/chat",
        json={"content": "问", "web_search": True},
        headers=h,
    )
    assert captured["tools"] == [{"type": "deepseek_web_search"}]


@pytest.fixture
async def client():
    from app.db import Base, get_db, get_session_factory
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
    from sqlalchemy.pool import StaticPool

    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    Session = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async def override_get_db():
        async with Session() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_session_factory] = lambda: Session
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()
    await engine.dispose()


async def _setup_chat(client, monkeypatch=None):
    r = await client.post(
        "/api/auth/register", json={"username": "alice", "password": "secret123"}
    )
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    cid = (await client.post("/api/conversations", json={}, headers=h)).json()["id"]
    return h, cid


async def test_chat_streams_content_events(client, monkeypatch):
    async def fake_stream(payload):
        yield {"choices": [{"delta": {"content": "你"}}]}
        yield {"choices": [{"delta": {"content": "好"}, "finish_reason": "stop"}]}

    monkeypatch.setattr(deepseek, "stream_upstream", fake_stream)
    h, cid = await _setup_chat(client)
    r = await client.post(
        f"/api/conversations/{cid}/chat", json={"content": "hi"}, headers=h
    )
    assert r.status_code == 200
    assert "text/event-stream" in r.headers["content-type"]
    assert "event: content" in r.text
    assert "event: done" in r.text


async def test_chat_error_event_on_upstream_failure(client, monkeypatch):
    async def boom(payload):
        raise httpx.ConnectError("down")
        yield  # pragma: no cover

    monkeypatch.setattr(deepseek, "stream_upstream", boom)
    h, cid = await _setup_chat(client)
    r = await client.post(
        f"/api/conversations/{cid}/chat", json={"content": "hi"}, headers=h
    )
    assert r.status_code == 200
    assert "event: error" in r.text
    assert "event: done" not in r.text


async def test_chat_persists_user_and_assistant_messages(client, monkeypatch):
    async def fake_stream(payload):
        yield {"choices": [{"delta": {"content": "答"}, "finish_reason": "stop"}]}

    monkeypatch.setattr(deepseek, "stream_upstream", fake_stream)
    h, cid = await _setup_chat(client)
    await client.post(f"/api/conversations/{cid}/chat", json={"content": "问"}, headers=h)
    msgs = (await client.get(f"/api/conversations/{cid}/messages", headers=h)).json()
    assert [m["role"] for m in msgs] == ["user", "assistant"]
    assert msgs[0]["content"] == "问"
    assert msgs[1]["content"] == "答"
