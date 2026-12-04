"""Refresh-token rotation, cookie transport, reuse detection and logout."""

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.api.auth.utils import create_refresh_token
from app.models.refresh_session import RefreshSession
from tests.helpers import cookie_headers, insert_donor, refresh_cookie

LOGIN = "/api/v1/auth/donor/login"
REFRESH = "/api/v1/auth/refresh"
LOGOUT = "/api/v1/auth/logout"


async def _login(client: AsyncClient) -> tuple[dict, str]:
    response = await client.post(LOGIN, json={"email": "donor1@example.com", "password": "Secret123"})
    assert response.status_code == 200, response.text
    assert "refresh_token" not in response.json()
    return response.json(), refresh_cookie(response)


@pytest.mark.asyncio
async def test_refresh_rotates_http_only_cookie(client: AsyncClient, test_session):
    await insert_donor(test_session)
    _, first_cookie = await _login(client)
    response = await client.post(REFRESH, headers=cookie_headers(first_cookie))
    assert response.status_code == 200
    second_cookie = refresh_cookie(response)
    assert second_cookie != first_cookie
    assert "refresh_token" not in response.json()

    rows = (await test_session.execute(select(RefreshSession))).scalars().all()
    assert len(rows) == 2
    assert sum(1 for row in rows if row.revoked_at is None) == 1


@pytest.mark.asyncio
async def test_reuse_revokes_every_token_for_the_user(client: AsyncClient, test_session):
    await insert_donor(test_session)
    _, first = await _login(client)
    rotated = await client.post(REFRESH, headers=cookie_headers(first))
    second = refresh_cookie(rotated)

    replay = await client.post(REFRESH, headers=cookie_headers(first))
    assert replay.status_code == 401
    assert 'Max-Age=0' in replay.headers['set-cookie']
    assert 'Path=/api/v1/auth' in replay.headers['set-cookie']
    after = await client.post(REFRESH, headers=cookie_headers(second))
    assert after.status_code == 401


@pytest.mark.asyncio
async def test_logout_revokes_refresh_cookie(client: AsyncClient, test_session):
    await insert_donor(test_session)
    _, token = await _login(client)
    response = await client.post(LOGOUT, headers=cookie_headers(token))
    assert response.status_code == 200
    assert "lc_refresh_token" in response.headers.get("set-cookie", "")
    assert (await client.post(REFRESH, headers=cookie_headers(token))).status_code == 401


@pytest.mark.asyncio
async def test_logout_with_garbage_cookie_is_ok(client: AsyncClient):
    assert (await client.post(LOGOUT, headers=cookie_headers("nope"))).status_code == 200


@pytest.mark.asyncio
async def test_untracked_signed_refresh_token_is_rejected_and_revokes_user_sessions(client: AsyncClient, test_session):
    donor = await insert_donor(test_session)
    _, live = await _login(client)
    forged = create_refresh_token({
        "sub": donor.id,
        "user_type": "donor",
        "email": donor.email,
        "tv": donor.token_version,
    })
    rejected = await client.post(REFRESH, headers=cookie_headers(forged))
    assert rejected.status_code == 401
    assert (await client.post(REFRESH, headers=cookie_headers(live))).status_code == 401


@pytest.mark.asyncio
async def test_retry_logout_after_rotation_and_lost_response(client, test_session):
    await insert_donor(test_session)
    _, parent = await _login(client)
    rotated = await client.post(REFRESH, headers=cookie_headers(parent))
    child = refresh_cookie(rotated)
    for _ in range(2):
        reply = await client.post(LOGOUT, headers=cookie_headers(parent))
        assert reply.status_code == 200
        assert "no-store" in reply.headers["cache-control"].split(", ")
    assert (await client.post(REFRESH, headers=cookie_headers(child))).status_code == 401


async def test_logout_invalidates_access_only_for_its_session(client, test_session):
    donor = await insert_donor(test_session)
    first, cookie = await _login(client)
    other, _ = await _login(client)
    rotated = await client.post(REFRESH, headers=cookie_headers(cookie))
    assert rotated.status_code == 200
    profile = f"/api/v1/donors/{donor.id}"

    async def profile_status(login):
        headers = {"Authorization": "Bearer " + login["access_token"]}
        return (await client.get(profile, headers=headers)).status_code

    assert await profile_status(first) == 200
    assert (
        await client.post(LOGOUT, headers=cookie_headers(refresh_cookie(rotated)))
    ).status_code == 200
    assert await profile_status(first) == 401
    assert await profile_status(rotated.json()) == 401
    assert await profile_status(other) == 200
