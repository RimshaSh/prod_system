"""Model registry: imports every module's models so Base.metadata is complete (used by Alembic)."""

from app.modules.auth.models import RefreshToken  # noqa: F401
from app.modules.users.models import Team, User  # noqa: F401
