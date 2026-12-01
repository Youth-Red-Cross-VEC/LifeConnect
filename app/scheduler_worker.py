"""
Dedicated scheduler process: `python -m app.scheduler_worker`.

Runs the background jobs without serving HTTP. Run exactly one of these;
web workers keep SCHEDULER_ENABLED=false.
"""

import asyncio
import os
import signal

from app.config import get_settings
from app.core.database import init_db
from app.core.logging import setup_logging
from app.core.scheduler import start_scheduler_if_enabled


async def main() -> None:
    setup_logging()
    settings = get_settings()
    database = init_db(
        database_url=settings.DATABASE_URL,
        pool_size=2,
        max_overflow=2,
        pool_timeout=settings.DATABASE_POOL_TIMEOUT,
        pool_recycle=settings.DATABASE_POOL_RECYCLE,
    )
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    try:
        if os.name == "posix":
            loop.add_signal_handler(signal.SIGTERM, stop.set)
        try:
            if settings.APP_ENV in {"staging", "production"}:
                await database.verify_runtime_role()
            scheduler = start_scheduler_if_enabled(settings, database)
            if scheduler is None:
                raise SystemExit("Dedicated scheduler requires SCHEDULER_ENABLED and RUN_SCHEDULER")
            try:
                await stop.wait()
            finally:
                scheduler.shutdown()
                # APScheduler dispatches its shutdown callback onto the loop.
                await asyncio.sleep(0)
        finally:
            if os.name == "posix":
                loop.remove_signal_handler(signal.SIGTERM)
    finally:
        await database.close()


if __name__ == "__main__":
    asyncio.run(main())
