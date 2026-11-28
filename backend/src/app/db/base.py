from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class for every ORM model.

    A domain model registers itself on `Base.metadata` when its module is
    imported. Alembic (#79) imports all domain models before autogenerate.
    """
