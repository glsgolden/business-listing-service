import enum


class ApprovalStatus(str, enum.Enum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    IN_REVIEW = "in_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    SYNCING = "syncing"
    SYNCED = "synced"
    SYNC_FAILED = "sync_failed"


class SyncStatus(str, enum.Enum):
    PENDING = "pending"
    SUCCESS = "success"
    FAILED = "failed"
    RATE_LIMITED = "rate_limited"
    SKIPPED = "skipped"


class PlatformName(str, enum.Enum):
    GOOGLE = "google"
    META = "meta"
    BING = "bing"
    APPLE = "apple"
    FOURSQUARE = "foursquare"
    JUSTDIAL = "justdial"
    SULEKHA = "sulekha"


class DayOfWeek(str, enum.Enum):
    MONDAY = "monday"
    TUESDAY = "tuesday"
    WEDNESDAY = "wednesday"
    THURSDAY = "thursday"
    FRIDAY = "friday"
    SATURDAY = "saturday"
    SUNDAY = "sunday"


class MediaType(str, enum.Enum):
    LOGO = "logo"
    COVER = "cover"
    PHOTO = "photo"
    VIDEO = "video"
    MENU = "menu"
    PRODUCT = "product"


class ChangeFieldType(str, enum.Enum):
    BASIC_INFO = "basic_info"
    HOURS = "hours"
    SOCIAL_URLS = "social_urls"
    PAYMENT_METHODS = "payment_methods"
    LANGUAGES = "languages"
    MEDIA = "media"
    CATEGORIES = "categories"


class UserRole(str, enum.Enum):
    CUSTOMER = "customer"
    AGENT = "agent"
    ADMIN = "admin"
