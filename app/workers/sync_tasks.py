import asyncio
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.core.security import decrypt_token
from app.db.session import AsyncSessionLocal
from app.models.platform import PlatformConnection, SyncJob
from app.services.adapters.registry import get_adapter
from app.workers.celery_app import celery_app

RETRY_BACKOFF_SECONDS = [60, 300, 900, 3600, 14400]  # 1m, 5m, 15m, 1h, 4h


@celery_app.task(name="app.workers.sync_tasks.process_sync_job", bind=True, max_retries=5)
def process_sync_job(self, sync_job_id: str) -> dict:
    """Entry point called by Celery — runs the async logic in an event loop."""
    return asyncio.run(_process_sync_job_async(uuid.UUID(sync_job_id)))


async def _process_sync_job_async(sync_job_id: uuid.UUID) -> dict:
    async with AsyncSessionLocal() as db:
        job = await db.get(SyncJob, sync_job_id)
        if job is None:
            return {"error": "sync job not found"}

        if job.status not in ("pending", "rate_limited"):
            return {"skipped": True, "reason": f"job status is '{job.status}'"}

        conn_stmt = select(PlatformConnection).where(
            PlatformConnection.business_id == job.business_id,
            PlatformConnection.platform == job.platform,
        )
        connection = (await db.execute(conn_stmt)).scalar_one_or_none()

        if connection is None or connection.connection_status != "connected":
            job.status = "failed"
            job.error_message = f"No active connection for platform '{job.platform}'"
            job.completed_at = datetime.now(timezone.utc)
            await db.commit()
            return {"status": "failed", "reason": "no connection"}

        job.attempt_count += 1
        job.attempted_at = datetime.now(timezone.utc)

        try:
            adapter = get_adapter(job.platform)
            access_token = decrypt_token(connection.access_token_enc)
            payload = adapter.transform_payload(job.payload or {}, job.fields_to_sync or [])

            response = await adapter.push(
                location_id=connection.external_location_id,
                access_token=access_token,
                payload=payload,
            )

            job.status = "success"
            job.platform_response = response
            job.completed_at = datetime.now(timezone.utc)
            await db.commit()
            return {"status": "success"}

        except Exception as exc:  # noqa: BLE001
            job.error_message = str(exc)[:2000]
            job.error_code = type(exc).__name__

            if job.attempt_count >= job.max_attempts:
                job.status = "failed"
                job.completed_at = datetime.now(timezone.utc)
            else:
                job.status = "pending"
                backoff = RETRY_BACKOFF_SECONDS[min(job.attempt_count - 1, len(RETRY_BACKOFF_SECONDS) - 1)]
                job.next_retry_at = datetime.now(timezone.utc) + timedelta(seconds=backoff)
                # Re-enqueue with Celery's own countdown as the scheduling mechanism
                process_sync_job.apply_async(args=[str(job.id)], countdown=backoff)

            await db.commit()
            return {"status": job.status, "error": job.error_message}


@celery_app.task(name="app.workers.sync_tasks.enqueue_jobs_for_change_request")
def enqueue_jobs_for_change_request(change_request_id: str) -> dict:
    """
    Called right after a ChangeRequest is approved (see approval_service._finalize_approval,
    which creates the SyncJob rows). This task fans out one Celery task per pending job.
    """
    return asyncio.run(_enqueue_jobs_async(uuid.UUID(change_request_id)))


async def _enqueue_jobs_async(change_request_id: uuid.UUID) -> dict:
    async with AsyncSessionLocal() as db:
        stmt = select(SyncJob).where(
            SyncJob.change_request_id == change_request_id,
            SyncJob.status == "pending",
        )
        jobs = (await db.execute(stmt)).scalars().all()
        for job in jobs:
            process_sync_job.delay(str(job.id))
        return {"enqueued": len(jobs)}
