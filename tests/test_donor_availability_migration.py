"""Populated upgrade preserves donor state; new explicit pauses persist independently."""
import asyncio

import pytest

from tests.test_email_migration import _donor, _remove, _run
from tests.test_migrations import _database_urls, _run_alembic
from tests.test_upgrade_from_0004 import _fetch


@pytest.mark.parametrize("kind", ["sqlite", "postgres"])
def test_populated_availability_upgrade_and_roundtrip(tmp_path, kind):
    urls = dict(_database_urls(tmp_path))
    if kind not in urls:
        pytest.skip("requires disposable PostgreSQL")
    url = urls[kind]

    def migrate(*args):
        result = _run_alembic(url, *args)
        assert result.returncode == 0, result.stdout + result.stderr

    migrate("upgrade", "head")
    migrate("downgrade", "0014")
    try:
        asyncio.run(_run(url, _donor(1, "migration@example.com", kind)))
        before = asyncio.run(_fetch(url, "SELECT name, email, is_available FROM donor_details WHERE id='DON-1'"))
        migrate("upgrade", "head")
        assert asyncio.run(_fetch(url, "SELECT name, email, is_available FROM donor_details WHERE id='DON-1'")) == before
        assert not asyncio.run(_fetch(url, "SELECT availability_paused FROM donor_details WHERE id='DON-1'"))[0][0]
        asyncio.run(_run(url, ["UPDATE donor_details SET availability_paused=TRUE WHERE id='DON-1'"]))
        assert asyncio.run(_fetch(url, "SELECT availability_paused FROM donor_details WHERE id='DON-1'"))[0][0]
        migrate("check")
        migrate("downgrade", "0014")
        assert asyncio.run(_fetch(url, "SELECT name, email, is_available FROM donor_details WHERE id='DON-1'")) == before
        migrate("upgrade", "head")
    finally:
        asyncio.run(_run(url, _remove(1)))
        migrate("upgrade", "head")
