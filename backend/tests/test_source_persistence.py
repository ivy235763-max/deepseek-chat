async def _gen(chunks):
    for c in chunks:
        yield c


def test_chat_persists_sources_and_returns_them():
    """Sources must survive a reload: they belong on the stored assistant message."""
    import asyncio
    import json
    import httpx
    from httpx import ASGITransport, AsyncClient
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
    from sqlalchemy.pool import StaticPool

    from app import deepseek
    from app.db import Base, get_db, get_session_factory
    from app.main import app

    async def run():
        engine = create_async_engine(
            "sqlite+aiosqlite:///:memory:",
            poolclass=StaticPool,
            connect_args={"check_same_thread": False},
        )
        Session = async_sessionmaker(engine, expire_on_commit=False)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        async def override_get_db():
            async with Session() as s:
                yield s

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_session_factory] = lambda: Session

        async def fake_stream(payload):
            yield {"choices": [{"delta": {"content": "答"}}]}
            yield {
                "choices": [
                    {
                        "delta": {
                            "server_tool_calls": [
                                {
                                    "index": 0,
                                    "calls": [
                                        {
                                            "index": 0,
                                            "type": "deepseek_web_search",
                                            "sources": [
                                                {"type": "url", "url": "https://x", "title": "X"},
                                                {"type": "url", "url": "https://x", "title": "X dup"},
                                            ],
                                        }
                                    ],
                                }
                            ]
                        },
                        "finish_reason": "stop",
                    }
                ]
            }

        deepseek.stream_upstream = fake_stream
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            r = await ac.post(
                "/api/auth/register",
                json={"username": "uu", "password": "secret123"},
            )
            h = {"Authorization": f"Bearer {r.json()['token']}"}
            cid = (await ac.post("/api/conversations", json={}, headers=h)).json()["id"]
            stream = await ac.post(
                f"/api/conversations/{cid}/chat",
                json={"content": "问", "web_search": True},
                headers=h,
            )
            assert '"sources": [{"url": "https://x"' in stream.text or "https://x" in stream.text

            msgs = (await ac.get(f"/api/conversations/{cid}/messages", headers=h)).json()
            assert len(msgs) == 2
            assert msgs[1]["sources"] == [{"url": "https://x", "title": "X"}]
        app.dependency_overrides.clear()
        await engine.dispose()

    asyncio.run(run())
