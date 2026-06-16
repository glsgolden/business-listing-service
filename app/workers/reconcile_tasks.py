import asyncio

from sqlalchemy import select

from app.db.session import AsyncSessionLocal
from app.models.business import Business
from app.models.platform import PlatformConnection
from app.workers.celery_app import celery_app


@celery_app.task(name="app.workers.reconcile_tasks.run_weekly_reconciliation")
def run_weekly_reconciliation() -> dict:
    return asyncio.run(_run_reconciliation_async())


async def _run_reconciliation_async() -> dict:
    """
    For every active platform connection, fetch the live state from the
    platform and compare it against our last approved snapshot. Drift
    (e.g. someone edited the listing directly on Google) gets flagged
    for the business owner rather than silently overwritten.

    NOTE: the GET-and-diff calls per platform are intentionally left as
    a stub here — wire up adapter.fetch_current_state() per platform
    once each adapter implements it, then diff against
    BusinessApprovedSnapshot.snapshot for that business.
    """
    async with AsyncSessionLocal() as db:
        stmt = select(PlatformConnection).where(PlatformConnection.connection_status == "connected")
        connections = (await db.execute(stmt)).scalars().all()

        flagged = 0
        for conn in connections:
            business = await db.get(Business, conn.business_id)
            if business is None:
                continue
            # TODO: fetch current state from platform via adapter, diff vs.
            # the current BusinessApprovedSnapshot, and create a Notification
            # if fields differ. Left unimplemented intentionally — needs
            # each adapter's read-side methods before this can run for real.
            pass

        return {"connections_checked": len(connections), "drift_flagged": flagged}
