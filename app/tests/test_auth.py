import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_register(client: AsyncClient):
    resp = await client.post("/api/v1/auth/register", json={
        "name": "Алексей",
        "email": "alex@example.com",
        "password": "secret123",
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["email"] == "alex@example.com"
    assert data["role"] == "participant"
    assert data["points"] == 0


@pytest.mark.asyncio
async def test_register_duplicate(client: AsyncClient):
    payload = {"name": "Боб", "email": "bob@example.com", "password": "pass"}
    await client.post("/api/v1/auth/register", json=payload)
    resp = await client.post("/api/v1/auth/register", json=payload)
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_login_success(client: AsyncClient):
    await client.post("/api/v1/auth/register", json={
        "name": "Иван", "email": "ivan@example.com", "password": "mypass",
    })
    resp = await client.post("/api/v1/auth/login", json={
        "email": "ivan@example.com", "password": "mypass",
    })
    assert resp.status_code == 200
    assert "access_token" in resp.json()


@pytest.mark.asyncio
async def test_login_wrong_password(client: AsyncClient):
    await client.post("/api/v1/auth/register", json={
        "name": "Петр", "email": "petr@example.com", "password": "correct",
    })
    resp = await client.post("/api/v1/auth/login", json={
        "email": "petr@example.com", "password": "wrong",
    })
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_me(client: AsyncClient):
    await client.post("/api/v1/auth/register", json={
        "name": "Ольга", "email": "olga@example.com", "password": "pass",
    })
    login = await client.post("/api/v1/auth/login", json={
        "email": "olga@example.com", "password": "pass",
    })
    token = login.json()["access_token"]
    resp = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert resp.json()["email"] == "olga@example.com"
