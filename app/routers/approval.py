import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, require_agent
from app.db.session import get_db
from app.models.user import Agent, User
from app.schemas.approval import (
    AssignAgentRequest,
    ChangeRequestCreate,
    ChangeRequestDetailOut,
    ChangeRequestOut,
    ReviewSubmit,
)
from app.services import approval_service
from app.services.business_service import assert_owns_business, get_business_or_404
from app.workers.sync_tasks import enqueue_jobs_for_change_request

router = APIRouter(prefix="/api/v1", tags=["approval-workflow"])


# ----------------------------------------------------------------------
# Customer-facing: submit a change for review
# ----------------------------------------------------------------------


@router.post(
    "/businesses/{business_id}/change-requests",
    response_model=ChangeRequestOut,
    status_code=status.HTTP_201_CREATED,
    summary="Submit business data changes for agent review",
)
async def submit_change_request(
    business_id: uuid.UUID,
    payload: ChangeRequestCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    business = await get_business_or_404(db, business_id)
    assert_owns_business(business, current_user.id)
    return await approval_service.create_change_request(db, business, current_user.id, payload)


@router.get(
    "/businesses/{business_id}/change-requests",
    response_model=list[ChangeRequestOut],
    summary="List this business's submission history",
)
async def list_my_change_requests(
    business_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    business = await get_business_or_404(db, business_id)
    assert_owns_business(business, current_user.id)
    from sqlalchemy import select

    from app.models.approval import ChangeRequest

    stmt = select(ChangeRequest).where(ChangeRequest.business_id == business_id).order_by(
        ChangeRequest.submitted_at.desc()
    )
    return list((await db.execute(stmt)).scalars().all())


@router.get(
    "/change-requests/{change_request_id}",
    response_model=ChangeRequestDetailOut,
    summary="Get full detail (incl. field-level decisions) of a change request",
)
async def get_change_request(
    change_request_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cr = await approval_service.get_change_request_or_404(db, change_request_id)
    business = await get_business_or_404(db, cr.business_id)
    if business.owner_user_id != current_user.id and current_user.role not in ("agent", "admin"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not authorized to view this change request")
    return cr


# ----------------------------------------------------------------------
# Agent-facing: review queue, assignment, decision
# ----------------------------------------------------------------------


@router.get(
    "/agent/queue",
    response_model=list[ChangeRequestOut],
    summary="[Agent] List unassigned change requests awaiting review",
)
async def get_review_queue(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_agent),
):
    return await approval_service.list_queue(db)


@router.get(
    "/agent/my-assignments",
    response_model=list[ChangeRequestOut],
    summary="[Agent] List change requests currently assigned to me",
)
async def get_my_assignments(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_agent),
):
    from sqlalchemy import select

    agent_stmt = select(Agent).where(Agent.user_id == current_user.id)
    agent = (await db.execute(agent_stmt)).scalar_one_or_none()
    if agent is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No agent profile linked to this user")
    return await approval_service.list_pending_for_agent(db, agent.id)


@router.post(
    "/change-requests/{change_request_id}/assign",
    response_model=ChangeRequestOut,
    summary="[Agent] Assign a change request to an agent (self or specified)",
)
async def assign_change_request(
    change_request_id: uuid.UUID,
    payload: AssignAgentRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_agent),
):
    cr = await approval_service.get_change_request_or_404(db, change_request_id)

    agent_id = payload.agent_id
    if agent_id is None:
        from sqlalchemy import select

        agent_stmt = select(Agent).where(Agent.user_id == current_user.id)
        agent = (await db.execute(agent_stmt)).scalar_one_or_none()
        if agent is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "No agent profile linked to this user")
        agent_id = agent.id

    return await approval_service.assign_agent(db, cr, agent_id)


@router.post(
    "/change-requests/{change_request_id}/review",
    response_model=ChangeRequestOut,
    summary="[Agent] Approve or reject a change request — approval triggers platform sync",
)
async def review_change_request(
    change_request_id: uuid.UUID,
    payload: ReviewSubmit,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_agent),
):
    from sqlalchemy import select

    cr = await approval_service.get_change_request_or_404(db, change_request_id)

    agent_stmt = select(Agent).where(Agent.user_id == current_user.id)
    agent = (await db.execute(agent_stmt)).scalar_one_or_none()
    if agent is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No agent profile linked to this user")

    updated = await approval_service.submit_review(db, cr, agent.id, payload)

    # If approved, sync_jobs rows already exist (created in _finalize_approval) —
    # fan them out to Celery workers now.
    if updated.status == "syncing":
        enqueue_jobs_for_change_request.delay(str(updated.id))

    return updated
