import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.approval import (
    BusinessApprovedSnapshot,
    ChangeRequest,
    ChangeRequestField,
    ReviewAuditLog,
)
from app.models.business import Business
from app.models.platform import PlatformConnection, SyncJob
from app.models.user import Agent
from app.schemas.approval import ChangeRequestCreate, ReviewSubmit

# ----------------------------------------------------------------------
# Submission (customer side)
# ----------------------------------------------------------------------


async def create_change_request(
    db: AsyncSession,
    business: Business,
    submitted_by: uuid.UUID,
    data: ChangeRequestCreate,
) -> ChangeRequest:
    """
    Customer submits an edit. This NEVER writes to the live `businesses`
    row directly for anything that needs sync — it creates a queued
    ChangeRequest instead. The `businesses` table itself can still be
    updated for the customer's own in-app preview, but propagation to
    Google/Meta/Bing only ever originates from an *approved* request.
    """
    # Determine version: increment if there's a prior request for this business
    prior_count_stmt = select(func.count(ChangeRequest.id)).where(ChangeRequest.business_id == business.id)
    prior_count = (await db.execute(prior_count_stmt)).scalar_one()

    change_request = ChangeRequest(
        business_id=business.id,
        submitted_by=submitted_by,
        changed_fields=data.changed_fields,
        submitted_data=data.submitted_data,
        submission_note=data.submission_note,
        status="submitted",
        version=prior_count + 1,
    )
    db.add(change_request)
    await db.flush()

    # Flatten submitted_data into individual field rows for granular review
    for section, fields in data.submitted_data.items():
        if isinstance(fields, dict):
            for key, value in fields.items():
                db.add(
                    ChangeRequestField(
                        change_request_id=change_request.id,
                        field_name=f"{section}.{key}",
                        new_value=str(value),
                    )
                )
        else:
            db.add(
                ChangeRequestField(
                    change_request_id=change_request.id,
                    field_name=section,
                    new_value=str(fields),
                )
            )

    db.add(
        ReviewAuditLog(
            change_request_id=change_request.id,
            user_id=submitted_by,
            action="submitted",
            details={"changed_fields": data.changed_fields},
        )
    )

    await db.commit()
    await db.refresh(change_request)
    return change_request


# ----------------------------------------------------------------------
# Assignment
# ----------------------------------------------------------------------


async def auto_assign_agent(db: AsyncSession) -> Agent | None:
    """Pick the available agent with the fewest currently-assigned in-review requests."""
    stmt = (
        select(Agent, func.count(ChangeRequest.id).label("load"))
        .outerjoin(
            ChangeRequest,
            (ChangeRequest.assigned_agent_id == Agent.id) & (ChangeRequest.status == "in_review"),
        )
        .where(Agent.is_available.is_(True))
        .group_by(Agent.id)
        .order_by("load")
        .limit(1)
    )
    result = await db.execute(stmt)
    row = result.first()
    return row[0] if row else None


async def assign_agent(
    db: AsyncSession, change_request: ChangeRequest, agent_id: uuid.UUID | None
) -> ChangeRequest:
    if change_request.status not in ("submitted",):
        raise HTTPException(status.HTTP_409_CONFLICT, f"Cannot assign — request is '{change_request.status}'")

    agent = None
    if agent_id:
        agent = await db.get(Agent, agent_id)
        if agent is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Agent not found")
    else:
        agent = await auto_assign_agent(db)
        if agent is None:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "No available agents to assign")

    change_request.assigned_agent_id = agent.id
    change_request.assigned_at = datetime.now(timezone.utc)
    change_request.status = "in_review"
    change_request.review_started_at = datetime.now(timezone.utc)

    db.add(
        ReviewAuditLog(
            change_request_id=change_request.id,
            agent_id=agent.id,
            action="assigned",
            details={"agent_code": agent.agent_code},
        )
    )
    await db.commit()
    await db.refresh(change_request)
    return change_request


# ----------------------------------------------------------------------
# Review decision (agent side) — the gate
# ----------------------------------------------------------------------


async def submit_review(
    db: AsyncSession,
    change_request: ChangeRequest,
    agent_id: uuid.UUID,
    decision: ReviewSubmit,
) -> ChangeRequest:
    if change_request.status != "in_review":
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Cannot review — request is '{change_request.status}', expected 'in_review'",
        )

    # Apply per-field decisions if supplied
    if decision.field_decisions:
        field_stmt = select(ChangeRequestField).where(
            ChangeRequestField.change_request_id == change_request.id
        )
        existing_fields = {f.field_name: f for f in (await db.execute(field_stmt)).scalars().all()}
        for fd in decision.field_decisions:
            field_row = existing_fields.get(fd.field_name)
            if field_row:
                field_row.agent_approved = fd.approved
                field_row.agent_note = fd.note

    if decision.decision == "approve":
        change_request.status = "approved"
        change_request.review_note = decision.review_note
        change_request.reviewed_at = datetime.now(timezone.utc)

        db.add(
            ReviewAuditLog(
                change_request_id=change_request.id,
                agent_id=agent_id,
                action="approved",
                details={"review_note": decision.review_note},
            )
        )
        await db.commit()
        await db.refresh(change_request)

        # Build the approved snapshot + enqueue sync jobs
        await _finalize_approval(db, change_request, agent_id)

    else:  # reject
        if not decision.rejection_reason:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "rejection_reason is required when rejecting")
        change_request.status = "rejected"
        change_request.review_note = decision.review_note
        change_request.rejection_reason = decision.rejection_reason
        change_request.reviewed_at = datetime.now(timezone.utc)

        db.add(
            ReviewAuditLog(
                change_request_id=change_request.id,
                agent_id=agent_id,
                action="rejected",
                details={"rejection_reason": decision.rejection_reason},
            )
        )
        await db.commit()
        await db.refresh(change_request)

    return change_request


async def _finalize_approval(db: AsyncSession, change_request: ChangeRequest, agent_id: uuid.UUID) -> None:
    """
    Called only after a ChangeRequest reaches 'approved'. Creates the
    immutable approved snapshot and enqueues one SyncJob per connected
    platform. This is the ONLY code path that may create SyncJob rows —
    enforcing that nothing syncs externally without agent sign-off.
    """
    # Supersede any prior "current" snapshot
    prior_stmt = select(BusinessApprovedSnapshot).where(
        BusinessApprovedSnapshot.business_id == change_request.business_id,
        BusinessApprovedSnapshot.is_current.is_(True),
    )
    prior = (await db.execute(prior_stmt)).scalar_one_or_none()
    if prior:
        prior.is_current = False
        prior.superseded_at = datetime.now(timezone.utc)

    snapshot = BusinessApprovedSnapshot(
        business_id=change_request.business_id,
        change_request_id=change_request.id,
        approved_by=agent_id,
        approved_at=datetime.now(timezone.utc),
        snapshot=change_request.submitted_data,
        is_current=True,
    )
    db.add(snapshot)

    # Enqueue a SyncJob per connected, active platform
    conn_stmt = select(PlatformConnection).where(
        PlatformConnection.business_id == change_request.business_id,
        PlatformConnection.connection_status == "connected",
    )
    connections = (await db.execute(conn_stmt)).scalars().all()

    change_request.status = "syncing" if connections else "synced"

    for conn in connections:
        db.add(
            SyncJob(
                change_request_id=change_request.id,
                business_id=change_request.business_id,
                platform=conn.platform,
                fields_to_sync=change_request.changed_fields,
                payload=change_request.submitted_data,
                status="pending",
            )
        )

    db.add(
        ReviewAuditLog(
            change_request_id=change_request.id,
            agent_id=agent_id,
            action="sync_triggered",
            details={"platform_count": len(connections)},
        )
    )

    await db.commit()


# ----------------------------------------------------------------------
# Queries
# ----------------------------------------------------------------------


async def get_change_request_or_404(db: AsyncSession, change_request_id: uuid.UUID) -> ChangeRequest:
    stmt = (
        select(ChangeRequest)
        .where(ChangeRequest.id == change_request_id)
        .options(selectinload(ChangeRequest.fields))
    )
    result = await db.execute(stmt)
    cr = result.scalar_one_or_none()
    if cr is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Change request not found")
    return cr


async def list_pending_for_agent(db: AsyncSession, agent_id: uuid.UUID) -> list[ChangeRequest]:
    stmt = select(ChangeRequest).where(
        ChangeRequest.assigned_agent_id == agent_id,
        ChangeRequest.status == "in_review",
    )
    return list((await db.execute(stmt)).scalars().all())


async def list_queue(db: AsyncSession) -> list[ChangeRequest]:
    """Unassigned, submitted requests — the review queue."""
    stmt = select(ChangeRequest).where(ChangeRequest.status == "submitted").order_by(ChangeRequest.submitted_at)
    return list((await db.execute(stmt)).scalars().all())
