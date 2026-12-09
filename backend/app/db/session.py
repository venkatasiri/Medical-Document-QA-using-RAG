"""
Async SQLAlchemy engine and session factory.
"""

from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings

settings = get_settings()

# SQLite (used in tests) doesn't support pool_size/max_overflow
_is_sqlite = settings.database_url.startswith("sqlite")

# pool_pre_ping is intentionally disabled:
# asyncpg's ping uses a synchronous greenlet path that can conflict with
# the async event loop in certain contexts (health checks, lifespan hooks).
# Connection validity is guaranteed by the pool's recycle/timeout settings.
_engine_kwargs: dict = {
    "echo": settings.debug,
    "pool_pre_ping": False,
}
if not _is_sqlite:
    _engine_kwargs["pool_size"] = 10
    _engine_kwargs["max_overflow"] = 20
    _engine_kwargs["pool_recycle"] = 1800  # recycle connections every 30 minutes

engine = create_async_engine(settings.database_url, **_engine_kwargs)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)


async def get_async_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency: yield an async DB session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
