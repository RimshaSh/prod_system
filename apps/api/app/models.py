"""Model registry: imports every module's models so Base.metadata is complete (used by Alembic)."""

from app.modules.action_items.models import ActionItem  # noqa: F401
from app.modules.auth.models import RefreshToken  # noqa: F401
from app.modules.incidents.models import Incident, incident_services  # noqa: F401
from app.modules.participants.models import Participant  # noqa: F401
from app.modules.services.models import Service  # noqa: F401
from app.modules.status_updates.models import StatusUpdate  # noqa: F401
from app.modules.timeline.models import TimelineEntry  # noqa: F401
from app.modules.users.models import Team, User  # noqa: F401
