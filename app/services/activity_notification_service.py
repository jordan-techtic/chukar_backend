"""Side effects (email) for marketing activity lifecycle."""

from app.clients.sendgrid_client import SendGridClient
from app.models.activity import Activity

EMAIL_SEND_ACTIVITY_TYPE = "Email send"


class ActivityNotificationService:
    """Dispatches activity-related notifications through external adapters."""

    def __init__(self, sendgrid_client: SendGridClient | None = None) -> None:
        self._sendgrid = sendgrid_client or SendGridClient()

    def notify_activity_created(self, activity: Activity) -> None:
        """Send notifications appropriate to the activity type (non-blocking for API)."""
        if activity.activity_type != EMAIL_SEND_ACTIVITY_TYPE:
            return
        try:
            self._sendgrid.send_activity_email_notification(
                activity_name=activity.activity_name,
                notes=activity.description,
            )
        except Exception:
            # Activity creation must succeed even when notification delivery fails.
            return