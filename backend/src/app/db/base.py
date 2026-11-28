from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class for every ORM model.

    A domain model registers itself on `Base.metadata` when its module is
    imported. `app.db.models` imports every domain model and `alembic/env.py`
    imports it before autogenerate, so a new model module must be added there.
    """
