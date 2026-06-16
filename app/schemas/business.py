import uuid
from datetime import datetime, time
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

# --- Business hours ---

VALID_DAYS = {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"}


class BusinessHoursIn(BaseModel):
    day: str = Field(..., description="One of: " + ", ".join(sorted(VALID_DAYS)))
    is_closed: bool = False
    open_time: time | None = None
    close_time: time | None = None
    has_break: bool = False
    break_start: time | None = None
    break_end: time | None = None


class BusinessHoursOut(BusinessHoursIn):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID


# --- Social URLs ---

VALID_SOCIAL_PLATFORMS = {
    "facebook", "instagram", "twitter_x", "linkedin", "youtube",
    "pinterest", "snapchat", "tiktok", "koo", "sharechat",
}


class SocialUrlIn(BaseModel):
    platform: str = Field(..., description="One of: " + ", ".join(sorted(VALID_SOCIAL_PLATFORMS)))
    profile_url: str = Field(..., max_length=500)
    username: str | None = Field(None, max_length=100)
    is_verified: bool = False
    follower_count: int | None = None
    is_active: bool = True


class SocialUrlOut(SocialUrlIn):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID


# --- Payment methods ---

VALID_PAYMENT_METHODS = {
    "cash", "upi", "google_pay", "phonepe", "paytm", "bhim", "amazon_pay",
    "whatsapp_pay", "mobikwik", "freecharge", "credit_card", "debit_card",
    "net_banking", "emi", "buy_now_pay_later", "cheque", "demand_draft",
    "sodexo", "neft", "rtgs",
}


class PaymentMethodIn(BaseModel):
    method: str = Field(..., description="One of: " + ", ".join(sorted(VALID_PAYMENT_METHODS)))
    is_active: bool = True
    notes: str | None = Field(None, max_length=200)


class PaymentMethodOut(PaymentMethodIn):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID


# --- Languages ---

VALID_PROFICIENCY = {"basic", "conversational", "fluent", "native"}


class BusinessLanguageIn(BaseModel):
    language_code: str = Field(..., max_length=10, description="ISO 639-1, e.g. 'hi', 'en', 'ta'")
    language_name: str = Field(..., max_length=50)
    proficiency: str = "fluent"
    is_primary: bool = False


class BusinessLanguageOut(BusinessLanguageIn):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID


# --- Business core ---

class BusinessBase(BaseModel):
    legal_name: str = Field(..., max_length=200)
    display_name: str = Field(..., max_length=100, description="Max 75 chars recommended for Meta compatibility")
    tagline: str | None = Field(None, max_length=255)
    description_short: str | None = Field(None, max_length=255, description="Meta limit")
    description_long: str | None = Field(None, max_length=1500, description="Google limit")
    founded_year: int | None = None

    primary_phone: str | None = Field(None, max_length=20)
    secondary_phone: str | None = Field(None, max_length=20)
    whatsapp_number: str | None = Field(None, max_length=20)
    email: EmailStr | None = None
    website_url: str | None = Field(None, max_length=500)

    address_line1: str | None = Field(None, max_length=200)
    address_line2: str | None = Field(None, max_length=200)
    landmark: str | None = Field(None, max_length=200)
    city: str | None = Field(None, max_length=100)
    district: str | None = Field(None, max_length=100)
    state: str | None = Field(None, max_length=100)
    postal_code: str | None = Field(None, max_length=10)
    country: str = Field("IN", max_length=2)
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    plus_code: str | None = Field(None, max_length=20)

    category_primary: str | None = Field(None, max_length=100)
    gstin: str | None = Field(None, max_length=15)
    udyam_number: str | None = Field(None, max_length=20)


class BusinessCreate(BusinessBase):
    pass


class BusinessUpdate(BaseModel):
    """All fields optional — only supplied fields trigger a change request."""
    legal_name: str | None = Field(None, max_length=200)
    display_name: str | None = Field(None, max_length=100)
    tagline: str | None = Field(None, max_length=255)
    description_short: str | None = Field(None, max_length=255)
    description_long: str | None = Field(None, max_length=1500)
    primary_phone: str | None = Field(None, max_length=20)
    whatsapp_number: str | None = Field(None, max_length=20)
    email: EmailStr | None = None
    website_url: str | None = Field(None, max_length=500)
    address_line1: str | None = Field(None, max_length=200)
    landmark: str | None = Field(None, max_length=200)
    city: str | None = Field(None, max_length=100)
    state: str | None = Field(None, max_length=100)
    postal_code: str | None = Field(None, max_length=10)
    category_primary: str | None = Field(None, max_length=100)

    hours: list[BusinessHoursIn] | None = None
    social_urls: list[SocialUrlIn] | None = None
    payment_methods: list[PaymentMethodIn] | None = None
    languages: list[BusinessLanguageIn] | None = None


class BusinessOut(BusinessBase):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    owner_user_id: uuid.UUID
    is_active: bool
    is_verified: bool
    plan: str
    created_at: datetime
    updated_at: datetime


class BusinessDetailOut(BusinessOut):
    """Full nested representation including all related data."""
    hours: list[BusinessHoursOut] = []
    social_urls: list[SocialUrlOut] = []
    payment_methods: list[PaymentMethodOut] = []
    languages: list[BusinessLanguageOut] = []
