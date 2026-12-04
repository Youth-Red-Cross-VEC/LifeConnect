"""Record a relay owner's evidence for one unresolved message."""

import argparse
import asyncio
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.database import init_db
from app.models.mail_delivery import MailDelivery
from app.services.mail_outbox import finish
from app.utils.dates import utcnow


async def reconcile(session: AsyncSession, job_id: str, result: str, review_id: str) -> None:
    job = await session.get(MailDelivery, job_id, with_for_update=True)
    if not job or job.state != "uncertain":
        raise ValueError("Delivery is not awaiting reconciliation")
    job.review_id = str(uuid.UUID(review_id))
    if result == "accepted":
        await finish(session, job, "accepted")
    elif result == "not-accepted":
        await finish(session, job, "pending" if job.attempts < 5 else "failed")
        job.due = utcnow()
    else:
        raise ValueError("Unknown relay outcome")


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("delivery_id", type=uuid.UUID)
    parser.add_argument("result", choices=["accepted", "not-accepted"])
    parser.add_argument("review_id", type=uuid.UUID, help="Opaque incident or evidence record ID")
    args = parser.parse_args()
    db = init_db(get_settings().DATABASE_URL)
    try:
        async with db.session_factory.begin() as session:
            await reconcile(session, str(args.delivery_id), args.result, str(args.review_id))
    finally:
        await db.close()


if __name__ == "__main__":
    asyncio.run(main())
