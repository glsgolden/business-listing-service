import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

ChangeFieldType = Literal[
    "basic_info", "hours", "social_urls", "payment_methods", "languages", "media", "categories"
]

ApprovalStatus = Literal[
    "draft", "submitted", "in_review", "approved", "rejected", "syncing", "synced", "sync_failed"
]


# --- Submitting a change request (customer-facing) ---

class ChangeRequestCreate(BaseModel):
    changed_fields: list[ChangeFieldType] = Field(..., min_length=1)
    submitted_data: dict[str, Any] = Field(
        ..., description="Snapshot of the new values for the changed sections only"
    )
    submission_note: str | None = Field(None, max_length=1000)


class ChangeRequestFieldOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    field_name: str
    old_value: str | None
    new_value: str
    agent_approved: bool | None
    agent_note: str | None


class ChangeRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    business_id: uuid.UUID
    submitted_by: uuid.UUID
    changed_fields: list[str]
    submitted_data: dict[str, Any]
    assigned_agent_id: uuid.UUID | None
    status: ApprovalStatus
    submission_note: str | None
    review_note: str | None
    rejection_reason: str | None
    version: int
    submitted_at: datetime
    reviewed_at: datetime | None
    synced_at: datetime | None


class ChangeRequestDetailOut(ChangeRequestOut):
    fields: list[ChangeRequestFieldOut] = []


# --- Agent review actions ---

class FieldDecision(BaseModel):
    field_name: str
    approved: bool
    note: str | None = Field(None, max_length=500)


class ReviewSubmit(BaseModel):
    """
    Agent's decision on a change request.

    - decision='approve' approves the whole request (optionally with
      per-field overrides in `field_decisions`).
    - decision='reject' requires `rejection_reason` and rejects the
      whole request — customer must edit and resubmit.
    """
    decision: Literal["approve", "reject"]
    review_note: str | None = Field(None, max_length=1000)
    rejection_reason: str | None = Field(None, max_length=1000)
    field_decisions: list[FieldDecision] | None = None


class AssignAgentRequest(BaseModel):
    agent_id: uuid.UUID | None = Field(
        None, description="If omitted, auto-assigns the least-loaded available agent"
    )


class AuditLogEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    action: str
    agent_id: uuid.UUID | None
    user_id: uuid.UUID | None
    details: dict[str, Any] | None
    created_at: datetime
