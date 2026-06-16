import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.platform import PlatformConnection, SyncJob
from app.models.user import User
from app.schemas.platform import PlatformConnectionOut, SyncJobOut
from app.services.business_service import assert_owns_business, get_business_or_404

router = APIRouter(prefix="/api/v1/businesses/{business_id}", tags=["sync"])


@router.get("/platform-connections", response_model=list[PlatformConnectionOut])
async def list_platform_connections(
    business_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    business = await get_business_or_404(db, business_id)
    assert_owns_business(business, current_user.id)
    stmt = select(PlatformConnection).where(PlatformConnection.business_id == business_id)
    return list((await db.execute(stmt)).scalars().all())


@router.get("/sync-jobs", response_model=list[SyncJobOut])
async def list_sync_jobs(
    business_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    business = await get_business_or_404(db, business_id)
    assert_owns_business(business, current_user.id)
    stmt = (
        select(SyncJob)
        .where(SyncJob.business_id == business_id)
        .order_by(SyncJob.created_at.desc())
        .limit(100)
    )
    return list((await db.execute(stmt)).scalars().all())


@router.get("/sync-jobs/{sync_job_id}", response_model=SyncJobOut)
async def get_sync_job(
    business_id: uuid.UUID,
    sync_job_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    business = await get_business_or_404(db, business_id)
    assert_owns_business(business, current_user.id)
    job = await db.get(SyncJob, sync_job_id)
    if job is None or job.business_id != business_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Sync job not found")
    return job
