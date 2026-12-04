"""
Tests for blood request API endpoints.
"""

from datetime import datetime, timedelta

import pytest
from httpx import AsyncClient


async def test_simultaneous_submissions_share_receipt(postgres_security_engine, monkeypatch):
    import asyncio

    from httpx import ASGITransport
    from sqlalchemy import func, select, update
    from sqlalchemy.ext.asyncio import async_sessionmaker

    from app.core.database import get_db
    from app.main import app
    from app.models.base import Base
    from app.models.blood_request import BloodRequestDetails
    from app.models.mail_delivery import MailDelivery
    from app.services.email_service import EmailService
    from app.utils.dates import utcnow
    from tests.helpers import insert_admin, insert_request

    sessions = async_sessionmaker(postgres_security_engine, expire_on_commit=False)
    async with postgres_security_engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    async with sessions() as session:
        await insert_request(session, 1)
        await insert_admin(session)

    async def dependency():
        async with sessions.begin() as session:
            yield session

    async def accept(self, recipients, details):
        return len(recipients)

    monkeypatch.setitem(app.dependency_overrides, get_db, dependency)
    monkeypatch.setattr(EmailService, "notify_admins_new_request", accept)
    body = {
        "patient_name": "Fixture Patient",
        "blood_group": "A+",
        "hospital_id": "HOSP-1",
        "contact_number": "9000000001",
        "patient_age": 40,
        "units_required": 2,
        "due_date": (datetime.now() + timedelta(days=1)).isoformat(),
    }
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as visitor:
        path = "/api/v1/blood-requests/"
        replies = await asyncio.gather(visitor.post(path, json=body), visitor.post(path, json=body))
        assert all(r.status_code == 201 for r in replies)
        assert replies[0].json() == replies[1].json()
        async with sessions() as session:
            assert await session.scalar(select(func.count()).select_from(MailDelivery)) == 1
        changed = await visitor.post(path, json={**body, "units_required": 3})
        assert changed.status_code == 201
        assert changed.json()["id"] != replies[0].json()["id"]
        async with sessions.begin() as session:
            await session.execute(
                update(BloodRequestDetails)
                .where(BloodRequestDetails.id == replies[0].json()["id"])
                .values(created_at=utcnow() - timedelta(minutes=3))
            )
        later = await visitor.post(path, json=body)
        assert later.status_code == 201
        assert later.json()["id"] != replies[0].json()["id"]


class TestBloodRequestEndpoints:
    """Test blood request management endpoints."""

    @pytest.mark.asyncio
    async def test_get_pending_requests_empty(self, admin_client: AsyncClient):
        """Test getting pending requests when empty (admin required)."""
        response = await admin_client.get("/api/v1/blood-requests/pending")
        
        assert response.status_code == 200
        assert response.json() == []

    @pytest.mark.asyncio
    async def test_get_ongoing_requests_empty(self, admin_client: AsyncClient):
        """Test getting ongoing requests when empty (admin required)."""
        response = await admin_client.get("/api/v1/blood-requests/ongoing")
        
        assert response.status_code == 200
        assert response.json() == []

    @pytest.mark.asyncio
    async def test_get_closed_requests_empty(self, admin_client: AsyncClient):
        """Test getting closed requests when empty (admin required)."""
        response = await admin_client.get("/api/v1/blood-requests/closed")
        
        assert response.status_code == 200
        assert response.json() == []

    @pytest.mark.asyncio
    async def test_get_request_stats(self, admin_client: AsyncClient):
        """Test getting blood request statistics (admin required)."""
        response = await admin_client.get("/api/v1/blood-requests/stats/summary")
        
        assert response.status_code == 200
        data = response.json()
        assert "by_status" in data
        assert "by_blood_group" in data
        assert "total" in data

    @pytest.mark.asyncio
    async def test_get_blood_request_not_found(self, admin_client: AsyncClient):
        """Admin gets 404 for a non-existent blood request."""
        response = await admin_client.get("/api/v1/blood-requests/REQ-nonexistent")

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_get_blood_request_requires_auth(self, client: AsyncClient):
        """Blood request details are no longer public."""
        response = await client.get("/api/v1/blood-requests/REQ-nonexistent")

        assert response.status_code == 401


class TestAnalyticsEndpoints:
    """Test analytics endpoints (all require admin auth after C2 fix)."""

    @pytest.mark.asyncio
    async def test_dashboard_stats(self, admin_client: AsyncClient):
        """Test dashboard statistics endpoint (admin required)."""
        response = await admin_client.get("/api/v1/analytics/dashboard")
        
        assert response.status_code == 200
        data = response.json()
        assert "requests" in data
        assert "donors" in data
        assert "hospitals" in data

    @pytest.mark.asyncio
    async def test_donors_by_blood_group(self, admin_client: AsyncClient):
        """Test donors by blood group analytics (admin required)."""
        response = await admin_client.get("/api/v1/analytics/donors/by-blood-group")
        
        assert response.status_code == 200
        assert isinstance(response.json(), dict)

    @pytest.mark.asyncio
    async def test_donors_by_city(self, admin_client: AsyncClient):
        """Test donors by city analytics (admin required)."""
        response = await admin_client.get("/api/v1/analytics/donors/by-city")
        
        assert response.status_code == 200
        assert isinstance(response.json(), dict)

    @pytest.mark.asyncio
    async def test_monthly_request_stats(self, admin_client: AsyncClient):
        """Test monthly request statistics (admin required)."""
        response = await admin_client.get("/api/v1/analytics/requests/monthly")
        
        assert response.status_code == 200
        assert isinstance(response.json(), list)
