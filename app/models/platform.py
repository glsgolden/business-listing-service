import uuid
from datetime import datetime

from sqlalchemy import ARRAY, DateTime, ForeignKey, SmallInteger, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class PlatformConnection(Base):
    __tablename__ = "platform_connections"
    __table_args__ = (UniqueConstraint("business_id", "platform", name="uq_business_platform"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False
    )
    platform: Mapped[str] = mapped_column(String(20), nullable=False)
    external_account_id: Mapped[str | None] = mapped_column(String(200))
    external_location_id: Mapped[str | None] = mapped_column(String(200))
    external_location_name: Mapped[str | None] = mapped_column(String(500))

    # Encrypted at rest via app.core.security.encrypt_token / decrypt_token
    access_token_enc: Mapped[str | None] = mapped_column(Text)
    refresh_token_enc: Mapped[str | None] = mapped_column(Text)

    token_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    scopes: Mapped[list[str] | None] = mapped_column(ARRAY(String))
    connection_status: Mapped[str] = mapped_column(String(20), default="connected")
    last_token_refresh: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    connected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    business: Mapped["Business"] = relationship(back_populates="platform_connections")  # noqa: F821


class SyncJob(Base):
    """
    A single platform-push task. Always tied to a `change_request_id` —
    this is the enforcement point that guarantees nothing reaches Google,
    Meta, or Bing without having gone through agent approval first.
    """

    __tablename__ = "sync_jobs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    change_request_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("change_requests.id"), nullable=False
    )
    business_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("businesses.id"), nullable=False)
    platform: Mapped[str] = mapped_column(String(20), nullable=False)

    fields_to_sync: Mapped[list[str] | None] = mapped_column(ARRAY(String))
    payload: Mapped[dict | None] = mapped_column(JSONB)

    status: Mapped[str] = mapped_column(String(20), default="pending")
    attempt_count: Mapped[int] = mapped_column(SmallInteger, default=0)
    max_attempts: Mapped[int] = mapped_column(SmallInteger, default=5)
    next_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    platform_response: Mapped[dict | None] = mapped_column(JSONB)
    error_code: Mapped[str | None] = mapped_column(String(50))
    error_message: Mapped[str | None] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    attempted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    change_request: Mapped["ChangeRequest"] = relationship(back_populates="sync_jobs")  # noqa: F821
