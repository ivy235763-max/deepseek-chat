import pytest


async def _register(client, username="alice", password="secret123"):
    return await client.post(
        "/api/auth/register", json={"username": username, "password": password}
    )


@pytest.mark.asyncio
async def test_register_returns_token(client):
    r = await _register(client)
    assert r.status_code == 200
    body = r.json()
    assert body["token"]
    assert body["user"]["username"] == "alice"


@pytest.mark.asyncio
async def test_duplicate_username_returns_409(client):
    await _register(client)
    r = await _register(client)
    assert r.status_code == 409
    assert "用户名已存在" in r.json()["detail"]


@pytest.mark.asyncio
async def test_login_wrong_password_returns_401(client):
    await _register(client)
    r = await client.post(
        "/api/auth/login", json={"username": "alice", "password": "wrong"}
    )
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_me_returns_current_user(client):
    r = await _register(client)
    token = r.json()["token"]
    me = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["username"] == "alice"


@pytest.mark.asyncio
async def test_me_without_token_is_rejected(client):
    me = await client.get("/api/auth/me")
    assert me.status_code in (401, 403)


@pytest.mark.asyncio
async def test_long_password_does_not_500(client):
    r = await _register(client, username="bob", password="p" * 100)
    assert r.status_code == 200
