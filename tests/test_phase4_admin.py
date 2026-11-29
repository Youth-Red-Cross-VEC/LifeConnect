"""Administrator dashboard accuracy and stable collection pagination."""
from datetime import datetime

from sqlalchemy import event

from app.models.hospital import HospitalDetails
from tests.helpers import insert_admin, insert_donor, insert_request


async def test_dashboard_analytics_matches_actual_records(admin_client, test_session):
    await insert_donor(test_session, 1, active=True)
    await insert_donor(test_session, 2, active=False)
    for n, status in enumerate(("Pending", "Approved", "Closed", "Expired", "Declined"), 1):
        await insert_request(test_session, n, status=status)
    result = await admin_client.get("/api/v1/analytics/dashboard")
    assert result.status_code == 200
    data = result.json()
    assert data["donors"] == {"total": 2, "active": 1}
    assert data["hospitals"] == {"total": 1}
    assert data["requests"] == {"pending": 1, "ongoing": 1, "closed": 1, "expired": 1, "declined": 1, "total": 5}
    groups = await admin_client.get("/api/v1/analytics/donors/by-blood-group")
    assert groups.json()["O+"] == {"total": 2, "active": 1}
    months = await admin_client.get("/api/v1/analytics/requests/monthly")
    assert sum(row["count"] for row in months.json()) == 5


async def test_request_breakdowns_roll_up_both_dimensions_and_preserve_legacy_status(admin_client, test_session):
    dashboard_path = "/api/v1/analytics/dashboard"
    summary_path = "/api/v1/blood-requests/stats/summary"
    empty = await admin_client.get(dashboard_path)
    assert empty.status_code == 200
    assert empty.json()["donors"] == {"total": 0, "active": 0}
    assert empty.json()["requests_by_blood_group"] == {}

    for n, (status, group) in enumerate(
        (("Pending", "O+"), ("Pending", "A+"), ("Approved", "O+"), ("Not Approved", "O+")), start=1,
    ):
        await insert_request(test_session, n, status=status, blood_group=group)

    statements = []

    def record_select(_conn, _cursor, statement, _params, _context, _many):
        if statement.lstrip().startswith("SELECT"):
            statements.append(statement)

    engine = test_session.bind.sync_engine
    event.listen(engine, "before_cursor_execute", record_select)
    try:
        dashboard = await admin_client.get(dashboard_path)
        summary = await admin_client.get(summary_path)
    finally:
        event.remove(engine, "before_cursor_execute", record_select)

    assert dashboard.status_code == summary.status_code == 200
    assert sum("FROM blood_request_details" in query for query in statements) == 2
    assert sum("FROM donor_details" in query for query in statements) == 1
    assert dashboard.json()["requests"] == {
        "pending": 2, "ongoing": 1, "closed": 0, "expired": 0, "declined": 0, "total": 4,
    }
    assert dashboard.json()["requests_by_blood_group"] == {"O+": 3, "A+": 1}
    assert summary.json() == {
        "by_status": {"Pending": 2, "Approved": 1, "Not Approved": 1},
        "by_blood_group": {"O+": 3, "A+": 1},
        "total": 4,
    }


async def test_admin_and_donor_pages_break_timestamp_ties_deterministically(admin_client, test_session):
    for n in (3, 1, 2):
        donor = await insert_donor(test_session, n)
        account = await insert_admin(test_session, n)
        donor.created_at = account.created_at = datetime(2030, 1, 1)
    await test_session.commit()
    for path, prefix in (("donors", "DON"), ("admins", "ADM")):
        first = await admin_client.get(f"/api/v1/{path}/?page=1&page_size=2")
        second = await admin_client.get(f"/api/v1/{path}/?page=2&page_size=2")
        assert first.status_code == second.status_code == 200
        assert [row["id"] for row in first.json()["items"]] == [f"{prefix}-1", f"{prefix}-2"]
        assert second.json()["items"][0]["id"] == f"{prefix}-3"


async def test_hospital_pages_break_equal_name_ties_without_skipping_branches(admin_client, test_session):
    for n in (3, 1, 2):
        test_session.add(HospitalDetails(id=f"HOSP-{n}", hospital_name="Equal Clinic", branch=f"Branch {n}",
                                         hospital_address="1 Test Street", city="Chennai", state="TN", country="India", pincode="600001"))
    await test_session.commit()
    first = await admin_client.get("/api/v1/hospitals/?page=1&page_size=2")
    second = await admin_client.get("/api/v1/hospitals/?page=2&page_size=2")
    assert first.status_code == second.status_code == 200
    assert [row["id"] for row in first.json()["items"]] == ["HOSP-1", "HOSP-2"]
    assert [row["id"] for row in second.json()["items"]] == ["HOSP-3"]
