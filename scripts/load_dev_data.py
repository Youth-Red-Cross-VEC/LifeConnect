#!/usr/bin/env python
"""Load synthetic fixtures into local development or isolated staging.

    python scripts/load_dev_data.py            # one bootstrap admin (docs/initial_data.sql)
    python scripts/load_dev_data.py --full     # 2 admins, 10 donors, hospitals, requests (docs/SyntheticData.sql)
    python scripts/load_dev_data.py --staging --full  # explicit staging opt-in
    python scripts/load_dev_data.py --database-url postgresql+asyncpg://user:pw@localhost/lifeconnect

Seed accounts have password login disabled by default. To exercise local login, supply a private
DEV_SEED_PASSWORD in the loader process environment. The loader refuses these targets:

  * APP_ENV=production (any capitalisation): refused.
  * APP_ENV=staging: requires --staging and the dedicated staging runtime database.
  * the database already holds any admin or donor account (a copy of real data restored "just for testing",
    a staging database, a production database with APP_ENV set wrongly): refused. Seed an EMPTY database.

Run `alembic upgrade head` first. Do not pipe the .sql files into psql by hand: that has no guard at all.
Uses DATABASE_URL and APP_ENV from the environment/.env unless --database-url is given.
"""

import argparse
import asyncio
import os
import sys
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sqlalchemy import text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402
from sqlalchemy.exc import ArgumentError  # noqa: E402
from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402

BOOTSTRAP = ROOT / "docs" / "initial_data.sql"
FULL = ROOT / "docs" / "SyntheticData.sql"
GUARDED_TABLES = ("admin_details", "donor_details")


def async_url(url: str) -> str:
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+asyncpg://", 1)
    return url


def refuse_reason(app_env: str, existing: dict[str, int]) -> Optional[str]:
    """Why the seed must not be loaded, or None if it may be."""
    if app_env.strip().lower() == "production":
        return "APP_ENV is production: development fixtures must never be loaded here."
    populated = {table: n for table, n in existing.items() if n}
    if populated:
        found = ", ".join(f"{n} row(s) in {table}" for table, n in populated.items())
        return (
            f"the database is not empty ({found}). The dev seed adds administrator accounts, so "
            "it only loads into an empty database (run `alembic upgrade head` on a fresh one)."
        )
    return None


def split_statements(sql: str) -> list[str]:
    """Split a SQL script on ';', ignoring ';' inside '...' strings and '--' comments."""
    statements, current, i, n = [], [], 0, len(sql)
    in_string = False
    while i < n:
        ch = sql[i]
        if in_string:
            current.append(ch)
            if ch == "'":
                if i + 1 < n and sql[i + 1] == "'":  # '' is an escaped quote
                    current.append("'")
                    i += 1
                else:
                    in_string = False
        elif ch == "'":
            in_string = True
            current.append(ch)
        elif ch == "-" and sql.startswith("--", i):
            while i < n and sql[i] != "\n":
                i += 1
            continue
        elif ch == ";":
            statement = "".join(current).strip()
            if statement:
                statements.append(statement)
            current = []
        else:
            current.append(ch)
        i += 1
    tail = "".join(current).strip()
    if tail:
        statements.append(tail)
    return statements


async def load(url: str, sql: str, app_env: str, *, staging: bool = False) -> int:
    profile = app_env.strip().lower()
    reason = refuse_reason(profile, {})
    if reason:
        print(f"Refusing to load the dev data: {reason}", file=sys.stderr)
        return 2
    if (profile == "staging") != staging:
        print("Staging fixtures require both APP_ENV=staging and --staging.", file=sys.stderr)
        return 2
    if staging:
        try:
            target = make_url(url)
        except ArgumentError:
            print("Staging fixtures require a valid PostgreSQL URL.", file=sys.stderr)
            return 2
        if (
            target.drivername not in {"postgresql", "postgresql+asyncpg"}
            or target.query
            or target.database != "lifeconnect_staging"
            or target.username != "lifeconnect_runtime"
        ):
            print(
                "Staging fixtures require lifeconnect_runtime on lifeconnect_staging.",
                file=sys.stderr,
            )
            return 2
    engine = create_async_engine(async_url(url))
    try:
        async with engine.begin() as conn:
            if staging:
                await conn.execute(text("SET LOCAL lock_timeout = '5s'"))
                await conn.execute(
                    text("LOCK TABLE admin_details, donor_details IN SHARE ROW EXCLUSIVE MODE")
                )
            existing = {
                table: (await conn.execute(text(f"SELECT COUNT(*) FROM {table}"))).scalar()  # fixed table names
                for table in GUARDED_TABLES
            }
            reason = refuse_reason(app_env, existing)
            if reason:
                print(f"Refusing to load the dev data: {reason}", file=sys.stderr)
                return 2
            from app.api.auth.utils import hash_password_async
            from app.schemas.passwords import check_new_password

            secret = os.environ.get("DEV_SEED_PASSWORD")
            if secret is not None:
                check_new_password(secret)
            statements = split_statements(sql)
            for statement in statements:
                if secret and "'!disabled-dev-seed!'" in statement:
                    statement = statement.replace("'!disabled-dev-seed!'", ":seed_hash")
                    await conn.execute(text(statement), {"seed_hash": await hash_password_async(secret)})
                else:
                    await conn.execute(text(statement))
            print(f"Loaded {len(statements)} statements of synthetic {profile} data.")
            return 0
    finally:
        await engine.dispose()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--full", action="store_true", help="load docs/SyntheticData.sql instead of the bootstrap admin")
    parser.add_argument(
        "--staging", action="store_true", help="allow the dedicated empty staging database"
    )
    parser.add_argument("--database-url", help="target database (default: DATABASE_URL from the environment/.env)")
    args = parser.parse_args(argv)
    if args.staging and args.database_url:
        parser.error("--staging uses the configured DATABASE_URL")

    from app.config import get_settings  # reads .env

    settings = get_settings()
    url = args.database_url or settings.DATABASE_URL
    sql = (FULL if args.full else BOOTSTRAP).read_text(encoding="utf-8")
    return asyncio.run(load(url, sql, settings.APP_ENV, staging=args.staging))


if __name__ == "__main__":
    raise SystemExit(main())
