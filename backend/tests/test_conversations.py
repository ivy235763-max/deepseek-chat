import pytest


async def _auth(client, username):
    r = await client.post(
        "/api/auth/register", json={"username": username, "password": "secret123"}
    )
    token = r.json()["token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_create_and_list_conversation(client):
    h = await _auth(client, "alice")
    created = await client.post("/api/conversations", json={}, headers=h)
    assert created.status_code == 200
    cid = created.json()["id"]
    listing = await client.get("/api/conversations", headers=h)
    assert listing.status_code == 200
    assert [c["id"] for c in listing.json()] == [cid]
    assert listing.json()[0]["title"] == "新会话"


@pytest.mark.asyncio
async def test_rename_conversation(client):
    h = await _auth(client, "alice")
    cid = (await client.post("/api/conversations", json={}, headers=h)).json()["id"]
    r = await client.patch(
        f"/api/conversations/{cid}", json={"title": "改过名字"}, headers=h
    )
    assert r.status_code == 200
    assert r.json()["title"] == "改过名字"


@pytest.mark.asyncio
async def test_delete_conversation_removes_it(client):
    h = await _auth(client, "alice")
    cid = (await client.post("/api/conversations", json={}, headers=h)).json()["id"]
    assert (await client.delete(f"/api/conversations/{cid}", headers=h)).status_code == 204
    remaining = (await client.get("/api/conversations", headers=h)).json()
    assert remaining == []


@pytest.mark.asyncio
async def test_other_user_cannot_read_conversation(client):
    ha = await _auth(client, "alice")
    hb = await _auth(client, "bob")
    cid = (await client.post("/api/conversations", json={}, headers=ha)).json()["id"]
    r = await client.get(f"/api/conversations/{cid}/messages", headers=hb)
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_other_user_cannot_patch_or_delete(client):
    ha = await _auth(client, "alice")
    hb = await _auth(client, "bob")
    cid = (await client.post("/api/conversations", json={}, headers=ha)).json()["id"]
    assert (
        await client.patch(f"/api/conversations/{cid}", json={"title": "x"}, headers=hb)
    ).status_code == 404
    assert (await client.delete(f"/api/conversations/{cid}", headers=hb)).status_code == 404


@pytest.mark.asyncio
async def test_invalid_model_rejected(client):
    h = await _auth(client, "alice")
    cid = (await client.post("/api/conversations", json={}, headers=h)).json()["id"]
    r = await client.patch(
        f"/api/conversations/{cid}", json={"model": "gpt-4"}, headers=h
    )
    assert r.status_code == 422
