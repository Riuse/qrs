import pytest
from httpx import AsyncClient


async def _organizer_token(client: AsyncClient, email: str) -> str:
    await client.post("/api/v1/auth/register", json={"name": "O", "email": email, "password": "p"})
    login = await client.post("/api/v1/auth/login", json={"email": email, "password": "p"})
    token = login.json()["access_token"]
    await client.post(
        "/api/v1/auth/organizer-profile",
        json={"display_name": "Org"},
        headers={"Authorization": f"Bearer {token}"},
    )
    return token


async def _participant_token(client: AsyncClient, email: str) -> str:
    await client.post("/api/v1/auth/register", json={"name": "U", "email": email, "password": "p"})
    login = await client.post("/api/v1/auth/login", json={"email": email, "password": "p"})
    return login.json()["access_token"]


@pytest.mark.asyncio
async def test_create_and_list_merch(client: AsyncClient):
    token = await _organizer_token(client, "morg@x.com")
    resp = await client.post(
        "/api/v1/merch",
        json={"name": "Футболка ПММ", "price": "500.00", "stock": 100, "category": "clothing"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 201

    lst = await client.get("/api/v1/merch")
    assert any(i["name"] == "Футболка ПММ" for i in lst.json())


@pytest.mark.asyncio
async def test_order_insufficient_points(client: AsyncClient):
    org_token = await _organizer_token(client, "morg2@x.com")
    item_resp = await client.post(
        "/api/v1/merch",
        json={"name": "Кружка", "price": "1000.00", "stock": 10},
        headers={"Authorization": f"Bearer {org_token}"},
    )
    item_id = item_resp.json()["id"]

    user_token = await _participant_token(client, "buyer@x.com")
    resp = await client.post(
        "/api/v1/orders",
        json={"items": [{"merch_item_id": item_id, "quantity": 1}]},
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert resp.status_code == 402
