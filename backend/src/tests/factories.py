from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession


async def create[ModelT](session: AsyncSession, model: type[ModelT], **values: Any) -> ModelT:
    """Insert a model instance and flush it inside the current transaction.

    Domain-specific factories (#81+) wrap this helper with defaults.
    """
    instance = model(**values)
    session.add(instance)
    await session.flush()
    return instance
