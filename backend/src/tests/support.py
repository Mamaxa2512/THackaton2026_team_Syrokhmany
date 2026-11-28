from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class HarnessBase(DeclarativeBase):
    """Metadata for the harness self-test only.

    It is intentionally separate from `app.db.base.Base`, so the table never
    appears in application migrations.
    """


class HarnessRow(HarnessBase):
    __tablename__ = "harness_rows"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column()
