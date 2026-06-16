import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.business import Business
from app.schemas.business import BusinessCreate


async def create_business(db: AsyncSession, owner_user_id: uuid.UUID, data: BusinessCreate) -> Business:
    business = Business(owner_user_id=owner_user_id, **data.model_dump())
    db.add(business)
    await db.commit()
    await db.refresh(business)
    return business


async def get_business_or_404(db: AsyncSession, business_id: uuid.UUID, with_relations: bool = False) -> Business:
    stmt = select(Business).where(Business.id == business_id)
    if with_relations:
        stmt = stmt.options(
            selectinload(Business.hours),
            selectinload(Business.social_urls),
            selectinload(Business.payment_methods),
            selectinload(Business.languages),
        )
    result = await db.execute(stmt)
    business = result.scalar_one_or_none()
    if business is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Business not found")
    return business


async def list_businesses_for_owner(db: AsyncSession, owner_user_id: uuid.UUID) -> list[Business]:
    result = await db.execute(select(Business).where(Business.owner_user_id == owner_user_id))
    return list(result.scalars().all())


def assert_owns_business(business: Business, user_id: uuid.UUID) -> None:
    if business.owner_user_id != user_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You do not own this business")
