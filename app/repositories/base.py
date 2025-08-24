"""Base repository class."""

import uuid
from typing import Any, Generic, Protocol, TypeVar

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import DeclarativeBase

from app.core.logging import get_logger


class HasId(Protocol):
    """Protocol for models with an ID attribute."""

    id: Any


ModelType = TypeVar("ModelType", bound=DeclarativeBase)
logger = get_logger(__name__)


class BaseRepository(Generic[ModelType]):
    """Base repository for database operations."""

    def __init__(self, model: type[ModelType], session: AsyncSession):
        self.model = model
        self.session = session

    async def get_by_id(self, entity_id: uuid.UUID) -> ModelType | None:
        """Get entity by ID."""
        logger.info(
            "Getting entity by ID", entity_id=str(entity_id), model=self.model.__name__
        )
        result = await self.session.execute(
            select(self.model).where(self.model.id == entity_id)  # type: ignore
        )
        return result.scalar_one_or_none()

    async def get_all(self, limit: int = 100, offset: int = 0) -> list[ModelType]:
        """Get all entities with pagination."""
        logger.info(
            "Getting all entities",
            model=self.model.__name__,
            limit=limit,
            offset=offset,
        )
        result = await self.session.execute(
            select(self.model).limit(limit).offset(offset)
        )
        return list(result.scalars().all())

    async def create(self, **kwargs) -> ModelType:
        """Create new entity."""
        logger.info("Creating entity", model=self.model.__name__, data=kwargs)
        entity = self.model(**kwargs)
        self.session.add(entity)
        await self.session.flush()
        await self.session.refresh(entity)
        return entity

    async def update(self, entity_id: uuid.UUID, **kwargs) -> ModelType | None:
        """Update entity by ID."""
        logger.info(
            "Updating entity",
            entity_id=str(entity_id),
            model=self.model.__name__,
            data=kwargs,
        )
        await self.session.execute(
            update(self.model)
            .where(self.model.id == entity_id)  # type: ignore
            .values(**kwargs)
        )
        return await self.get_by_id(entity_id)

    async def delete(self, entity_id: uuid.UUID) -> bool:
        """Delete entity by ID."""
        logger.info(
            "Deleting entity", entity_id=str(entity_id), model=self.model.__name__
        )
        result = await self.session.execute(
            delete(self.model).where(self.model.id == entity_id)  # type: ignore
        )
        return result.rowcount > 0

    async def count(self, **filters) -> int:
        """Count entities with optional filters."""
        query = select(func.count(self.model.id))  # type: ignore
        for field, value in filters.items():
            query = query.where(getattr(self.model, field) == value)

        result = await self.session.execute(query)
        return result.scalar() or 0

    async def exists(self, **filters) -> bool:
        """Check if entity exists with given filters."""
        query = select(self.model.id)  # type: ignore
        for field, value in filters.items():
            query = query.where(getattr(self.model, field) == value)

        result = await self.session.execute(query.limit(1))
        return result.scalar_one_or_none() is not None
