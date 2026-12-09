"""
FastAPI dependency injection providers.
All shared resources are obtained through these functions.
"""

from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_async_session


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield an async database session."""
    async for session in get_async_session():
        yield session


def get_config() -> Settings:
    """Return application settings."""
    return get_settings()
