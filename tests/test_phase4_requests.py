"""All supported action/status combinations, deadlines, and stale approval windows."""
from datetime import timedelta
from unittest.mock import AsyncMock

import pytest

from app.core.request_status import BloodRequestStatus as S, can_transition
from app.repositories.blood_request import BloodRequestRepository
from app.services.email_service import EmailService
from app.utils.dates import utcnow
from tests.helpers import insert_request


@pytest.mark.parametrize("source", list(S))
@pytest.mark.parametrize("action,target", [("approve", S.APPROVED), ("decline", S.DECLINED), ("close", S.CLOSED)])
async def test_every_existing_action_and_status_combination(admin_client, test_session, source, action, target):
    await insert_request(test_session, status=source.value)
    path = f"/api/v1/blood-requests/REQ-1/{action}"
    body = {"units_donated": 0, "donation_date": utcnow().date().isoformat(), "send_certificates": False}
    response = await admin_client.post(path + ("?send_emails=false" if action == "approve" else ""),
                                       **({"json": body} if action == "close" else {}))
    assert response.status_code == (200 if can_transition(source.value, target) else 409)


async def test_overdue_approval_is_rejected_before_notifications_or_status_changes(admin_client, test_session, monkeypatch):
    request = await insert_request(test_session, status="Pending")
    request.due_date = utcnow() - timedelta(seconds=1)
    await test_session.commit()
    send = AsyncMock()
    monkeypatch.setattr(EmailService, "send_many", send)
    response = await admin_client.post("/api/v1/blood-requests/REQ-1/approve")
    assert response.status_code == 409 and "deadline" in response.json()["detail"]
    await test_session.refresh(request)
    assert request.status == "Pending"
    send.assert_not_called()


async def test_deadline_is_part_of_the_atomic_approval_write(test_session):
    request = await insert_request(test_session, status="Pending")
    request.due_date = utcnow() - timedelta(seconds=1)
    await test_session.commit()
    assert not await BloodRequestRepository(test_session).update_status(
        "REQ-1", S.APPROVED, expected_status="Pending",
    )
    await test_session.refresh(request)
    assert request.status == "Pending"


@pytest.mark.parametrize("source", list(S))
async def test_expiration_respects_every_status(test_session, source):
    request = await insert_request(test_session, status=source.value)
    request.due_date = utcnow() - timedelta(days=1)
    await test_session.commit()
    count = await BloodRequestRepository(test_session).expire_overdue_requests(utcnow().date())
    allowed = can_transition(source.value, S.EXPIRED)
    assert count == int(allowed)
    await test_session.refresh(request)
    assert request.status == (S.EXPIRED.value if allowed else source.value)


async def test_paginated_requests_have_stable_order_for_equal_deadlines(admin_client, test_session):
    for n in (3, 1, 2):
        await insert_request(test_session, n, status="Pending")
    first = await admin_client.get("/api/v1/blood-requests/pending?page=1&page_size=2")
    second = await admin_client.get("/api/v1/blood-requests/pending?page=2&page_size=2")
    assert first.status_code == second.status_code == 200
    assert [row["id"] for row in first.json()] == ["REQ-1", "REQ-2"]
    assert [row["id"] for row in second.json()] == ["REQ-3"]
    assert first.headers["X-Total-Count"] == "3"
