import httpx
import pytest

from app import deepseek
from app.db import Base, get_db, get_session_factory
from app.main import app
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool
from httpx import ASGITransport, AsyncClient


@pytest.fixture
async def client():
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


async def _setup(client):
    r = await client.post(
        "/api/auth/register", json={"username": "alice", "password": "secret123"}
    )
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    cid = (await client.post("/api/conversations", json={}, headers=h)).json()["id"]
    return h, cid


async def test_partial_answer_is_saved_when_upstream_errors(client, monkeypatch):
    """Review Focus #2/#3: text produced before a failure must survive."""

    async def partial_then_boom(payload):
        yield {"choices": [{"delta": {"content": "已经生成了一半"}}]}
        raise httpx.ConnectError("dropped")

    monkeypatch.setattr(deepseek, "stream_upstream", partial_then_boom)
    h, cid = await _setup(client)
    r = await client.post(
        f"/api/conversations/{cid}/chat", json={"content": "问"}, headers=h
    )
    assert "event: error" in r.text
    msgs = (await client.get(f"/api/conversations/{cid}/messages", headers=h)).json()
    assert [m["role"] for m in msgs] == ["user", "assistant"]
    assert msgs[1]["content"] == "已经生成了一半"


async def test_client_disconnect_saves_partial_answer(client, monkeypatch):
    """Review Focus #2: browser abort must not discard the partial answer."""
    import asyncio

    async def slow_stream(payload):
        yield {"choices": [{"delta": {"content": "半句"}}]}
        await asyncio.sleep(10)
        yield {"choices": [{"delta": {"content": "结束"}, "finish_reason": "stop"}]}

    monkeypatch.setattr(deepseek, "stream_upstream", slow_stream)
    h, cid = await _setup(client)

    async def read_a_bit():
        async with client.stream(
            "POST", f"/api/conversations/{cid}/chat",
            json={"content": "问"}, headers=h,
        ) as response:
            async for _ in response.aiter_text():
                break  # simulate the browser going away

    await read_a_bit()
    # Give the server-side cancellation a chance to propagate and save.
    for _ in range(50):
        await asyncio.sleep(0.1)
        msgs = (await client.get(f"/api/conversations/{cid}/messages", headers=h)).json()
        if len(msgs) == 2 and msgs[1]["content"]:
            break
    assert [m["role"] for m in msgs] == ["user", "assistant"]
    assert msgs[1]["content"].startswith("半句")


async def test_chat_bumps_conversation_updated_at(client, monkeypatch):
    async def fake_stream(payload):
        yield {"choices": [{"delta": {"content": "答"}, "finish_reason": "stop"}]}

    monkeypatch.setattr(deepseek, "stream_upstream", fake_stream)
    h, cid = await _setup(client)
    second = (await client.post("/api/conversations", json={}, headers=h)).json()["id"]
    await client.post(f"/api/conversations/{cid}/chat", json={"content": "问"}, headers=h)
    order = [c["id"] for c in (await client.get("/api/conversations", headers=h)).json()]
    assert order[0] == cid, f"chatted conversation should sort first, got {order}"
    assert second in order
