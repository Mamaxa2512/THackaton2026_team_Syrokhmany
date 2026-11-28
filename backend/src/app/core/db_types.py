"""SQLAlchemy types shared by several domains."""

from sqlalchemy import Enum

from app.core.enums import Language

language_enum = Enum(
    Language,
    name="language",
    values_callable=lambda enum: [item.value for item in enum],
)
