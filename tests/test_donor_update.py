"""PATCH /donors/{id} must persist every field its schema advertises (P1-17)."""

import pytest
from httpx import AsyncClient

from app.api.auth.utils import create_access_token
from tests.helpers import insert_donor
from datetime import timedelta
from app.utils.dates import utcnow
from app.repositories.donor import DonorRepository


def donor_headers(donor_id: str, email: str) -> dict:
    token = create_access_token({"sub": donor_id, "user_type": "donor", "email": email})
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_patch_persists_contact_and_address_fields(client: AsyncClient, test_session):
    donor = await insert_donor(test_session, 1)
    headers = donor_headers(donor.id, donor.email)

    response = await client.patch(
        f"/api/v1/donors/{donor.id}",
        headers=headers,
        json={
            "name": "New Name",
            "contact_number": "9111111111",
            "address": "99 New Street",
            "city": "Madurai",
            "state": "Tamil Nadu",
            "pincode": "625001",
        },
    )
    assert response.status_code == 200, response.text

    fetched = (await client.get(f"/api/v1/donors/{donor.id}", headers=headers)).json()
    assert fetched["name"] == "New Name"
    assert fetched["personal_details"]["contact_number"] == "9111111111"
    assert fetched["address"]["address"] == "99 New Street"
    assert fetched["address"]["city"] == "Madurai"
    assert fetched["address"]["state"] == "Tamil Nadu"
    assert fetched["address"]["pincode"] == "625001"


@pytest.mark.asyncio
async def test_patch_leaves_omitted_fields_unchanged(client: AsyncClient, test_session):
    donor = await insert_donor(test_session, 1)
    headers = donor_headers(donor.id, donor.email)

    await client.patch(f"/api/v1/donors/{donor.id}", headers=headers, json={"city": "Salem"})
    fetched = (await client.get(f"/api/v1/donors/{donor.id}", headers=headers)).json()
    assert fetched["address"]["city"] == "Salem"
    assert fetched["address"]["address"] == "1 Test Street"
    assert fetched["personal_details"]["contact_number"] == "9000000001"


@pytest.mark.asyncio
async def test_patch_rejects_invalid_values(client: AsyncClient, test_session):
    donor = await insert_donor(test_session, 1)
    headers = donor_headers(donor.id, donor.email)
    assert (await client.patch(f"/api/v1/donors/{donor.id}", headers=headers, json={"contact_number": "abc"})).status_code == 422
    assert (await client.patch(f"/api/v1/donors/{donor.id}", headers=headers, json={"blood_group": "Z+"})).status_code == 422


@pytest.mark.asyncio
async def test_patch_other_donor_is_forbidden(client: AsyncClient, test_session):
    a = await insert_donor(test_session, 1)
    b = await insert_donor(test_session, 2)
    response = await client.patch(
        f"/api/v1/donors/{b.id}", headers=donor_headers(a.id, a.email), json={"city": "X"}
    )
    assert response.status_code == 403


async def test_profile_edit_does_not_modify_shared_legacy_details(client, test_session):
    a = await insert_donor(test_session, 1)
    b = await insert_donor(test_session, 2)
    b.personal_details_id = a.personal_details_id
    b.address_id = a.address_id
    await test_session.commit()
    response = await client.patch(f"/api/v1/donors/{a.id}", headers=donor_headers(a.id, a.email),
                                  json={"contact_number": "9111111111", "city": "Madurai"})
    assert response.status_code == 200
    await test_session.refresh(b)
    other = (await client.get(f"/api/v1/donors/{b.id}", headers=donor_headers(b.id, b.email))).json()
    assert other["personal_details"]["contact_number"] == "9000000001"
    assert other["address"]["city"] == "Chennai"
    assert response.json()["personal_details"]["id"] != other["personal_details"]["id"]
    assert response.json()["address"]["id"] != other["address"]["id"]


async def test_explicit_availability_pause_survives_scheduled_reactivation(client, test_session):
    donor = await insert_donor(test_session)
    donor.last_donated_date = utcnow() - timedelta(days=120)
    await test_session.commit()
    headers = donor_headers(donor.id, donor.email)
    response = await client.patch(f"/api/v1/donors/{donor.id}", headers=headers, json={"is_available": False})
    assert response.status_code == 200 and response.json()["is_available"] is False
    await DonorRepository(test_session).reactivate_eligible_donors(utcnow().date() - timedelta(days=90))
    await test_session.commit()
    await test_session.refresh(donor)
    assert donor.is_available is False
    assert (await client.patch(f"/api/v1/donors/{donor.id}", headers=headers, json={"is_available": True})).json()["is_available"] is True


async def test_availability_cannot_bypass_cooldown_or_change_server_owned_fields(client, test_session):
    donor = await insert_donor(test_session)
    donor.last_donated_date = utcnow() - timedelta(days=1)
    await test_session.commit()
    headers = donor_headers(donor.id, donor.email)
    path = f"/api/v1/donors/{donor.id}"
    assert (await client.patch(path, headers=headers, json={"is_available": True})).status_code == 200
    assert await DonorRepository(test_session).get_active_by_blood_group("O+") == []
    for fields in ({"availability_paused": False}, {"active_status": True}, {"number_of_times_donated": 100}):
        assert (await client.patch(path, headers=headers, json=fields)).status_code == 422


async def test_shared_profile_failure_rolls_back_clones_and_edits(client, test_session, monkeypatch):
    a = await insert_donor(test_session, 1)
    b = await insert_donor(test_session, 2)
    b.personal_details_id = a.personal_details_id
    b.address_id = a.address_id
    await test_session.commit()

    async def fail(*args):
        raise RuntimeError("private synthetic failure")

    with monkeypatch.context() as patch:
        patch.setattr(DonorRepository, "update", fail)
        response = await client.patch("/api/v1/donors/DON-1", headers=donor_headers("DON-1", "donor1@example.com"),
                                      json={"contact_number": "9111111111", "city": "Madurai"})
        assert response.status_code == 500 and response.json()["error_id"]
        assert "private synthetic failure" not in response.text
    for n in (1, 2):
        body = (await client.get(f"/api/v1/donors/DON-{n}", headers=donor_headers(f"DON-{n}", f"donor{n}@example.com"))).json()
        assert body["personal_details"]["id"] == "PD-1"
        assert body["personal_details"]["contact_number"] == "9000000001"
        assert body["address"]["id"] == "AD-1"
        assert body["address"]["city"] == "Chennai"
