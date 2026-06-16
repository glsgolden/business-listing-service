import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

PlatformName = Literal["google", "meta", "bing", "apple", "foursquare", "justdial", "sulekha"]
SyncStatus = Literal["pending", "success", "failed", "rate_limited", "skipped"]


class PlatformConnectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    business_id: uuid.UUID
    platform: PlatformName
    external_location_id: str | None
    external_location_name: str | None
    connection_status: str
    token_expires_at: datetime | None
    connected_at: datetime


class SyncJobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    change_request_id: uuid.UUID
    business_id: uuid.UUID
    platform: PlatformName
    fields_to_sync: list[str] | None
    status: SyncStatus
    attempt_count: int
    error_message: str | None
    created_at: datetime
    completed_at: datetime | None


class SyncTriggerRequest(BaseModel):
    platforms: list[PlatformName] | None = None  # None = sync to all connected platforms
