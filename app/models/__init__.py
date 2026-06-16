"""
Importing every model here ensures SQLAlchemy's mapper registry sees all
classes before relationships (which reference each other by string name)
are resolved. Alembic's env.py imports this module for autogenerate too.
"""

from app.models.approval import (  # noqa: F401
    BusinessApprovedSnapshot,
    ChangeRequest,
    ChangeRequestField,
    ReviewAuditLog,
)
from app.models.business import Business  # noqa: F401
from app.models.business_details import (  # noqa: F401
    BusinessHours,
    BusinessLanguage,
    BusinessMedia,
    BusinessSocialUrl,
    BusinessSpecialHours,
    PaymentMethod,
)
from app.models.platform import PlatformConnection, SyncJob  # noqa: F401
from app.models.user import Agent, User  # noqa: F401
