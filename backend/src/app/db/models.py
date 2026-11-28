"""Import every domain model so Alembic sees the complete `Base.metadata`.

A model registers itself on `Base.metadata` only when its module is imported.
`alembic/env.py` imports this module before running autogenerate, therefore a
new domain with tables must be added to the list below. Alembic will not
detect models that are missing here.
"""

import app.agenda.models  # noqa: F401
import app.auth.models  # noqa: F401
import app.calendars.models  # noqa: F401
import app.events.models  # noqa: F401
import app.notifications.models  # noqa: F401
import app.organizers.models  # noqa: F401
import app.participation.models  # noqa: F401
import app.tasks.models  # noqa: F401
import app.users.models  # noqa: F401
