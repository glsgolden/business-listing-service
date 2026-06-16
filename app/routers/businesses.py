import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.business import BusinessCreate, BusinessDetailOut, BusinessOut
from app.services.business_service import (
    assert_owns_business,
    create_business,
    get_business_or_404,
    list_businesses_for_owner,
)

router = APIRouter(prefix="/api/v1/businesses", tags=["businesses"])


@router.post("", response_model=BusinessOut, status_code=status.HTTP_201_CREATED)
async def create_business_endpoint(
    payload: BusinessCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await create_business(db, current_user.id, payload)


@router.get("", response_model=list[BusinessOut])
async def list_my_businesses(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await list_businesses_for_owner(db, current_user.id)


@router.get("/{business_id}", response_model=BusinessDetailOut)
async def get_business(
    business_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    business = await get_business_or_404(db, business_id, with_relations=True)
    assert_owns_business(business, current_user.id)
    return business
