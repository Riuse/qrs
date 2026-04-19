import pytest
from httpx import AsyncClient


async def _register_organizer(client: AsyncClient, email: str) -> str:
    await client.post("/api/v1/auth/register", json={"name": "Org", "email": email, "password": "pass"})
    login = await client.post("/api/v1/auth/login", json={"email": email, "password": "pass"})
    token = login.json()["access_token"]
    await client.post(
        "/api/v1/auth/organizer-profile",
        json={"display_name": "Test Org", "organization": "МИРЭА"},
        headers={"Authorization": f"Bearer {token}"},
    )
    return token


@pytest.mark.asyncio
async def test_create_event(client: AsyncClient):
    token = await _register_organizer(client, "org1@example.com")
    resp = await client.post(
        "/api/v1/events",
        json={
            "title": "PyCon Russia",
            "date": "2026-06-01T10:00:00+03:00",
            "location": "Москва, Кремль",
            "city": "Москва",
            "topic": "Python",
            "capacity": 200,
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 201
    assert resp.json()["title"] == "PyCon Russia"


@pytest.mark.asyncio
async def test_create_event_forbidden_for_participant(client: AsyncClient):
    await client.post("/api/v1/auth/register", json={"name": "User", "email": "user1@example.com", "password": "p"})
    login = await client.post("/api/v1/auth/login", json={"email": "user1@example.com", "password": "p"})
    token = login.json()["access_token"]
    resp = await client.post(
        "/api/v1/events",
        json={"title": "Hack", "date": "2026-07-01T10:00:00+03:00", "location": "SPb", "capacity": 50},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_list_events_empty(client: AsyncClient):
    resp = await client.get("/api/v1/events")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)
