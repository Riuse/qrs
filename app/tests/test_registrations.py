import pytest
from httpx import AsyncClient

from app.modules.registrations.service import _generate_qr_token, _verify_qr_token


def test_qr_token_roundtrip():
    token = _generate_qr_token(user_id=1, event_id=42)
    result = _verify_qr_token(token)
    assert result == (1, 42)


def test_qr_token_tampered():
    token = _generate_qr_token(1, 1)
    parts = token.split(":")
    parts[1] = "999"           # tamper event_id
    assert _verify_qr_token(":".join(parts)) is None


def test_qr_token_invalid_format():
    assert _verify_qr_token("not-a-valid-token") is None


@pytest.mark.asyncio
async def test_register_for_unpublished_event(client: AsyncClient):
    # Register participant
    await client.post("/api/v1/auth/register", json={"name": "P", "email": "p@x.com", "password": "p"})
    login = await client.post("/api/v1/auth/login", json={"email": "p@x.com", "password": "p"})
    token = login.json()["access_token"]

    # event_id=9999 does not exist
    resp = await client.post("/api/v1/events/9999/register", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 404
