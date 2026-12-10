"""ORM models registered for metadata and migrations."""

from app.models.activity_type_catalog import ActivityTypeCatalog
from app.models.calendar_note import CalendarNote
from app.models.company_holiday import CompanyHoliday
from app.models.marketing_activity import MarketingActivity
from app.models.marketing_category import MarketingCategory
from app.models.marketing_event import MarketingEvent
from app.models.social_post import SocialPost
from app.models.user import User

__all__ = [
    "ActivityTypeCatalog",
    "CalendarNote",
    "CompanyHoliday",
    "MarketingActivity",
    "MarketingCategory",
    "MarketingEvent",
    "SocialPost",
    "User",
]