from collections.abc import AsyncIterator
import logging

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.models.base import Base

logger = logging.getLogger(__name__)

settings = get_settings()


def _create_engine(url: str) -> AsyncEngine:
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_async_engine(
        url,
        pool_pre_ping=True,
        connect_args=connect_args,
    )


engine: AsyncEngine = _create_engine(settings.database_url)
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db() -> AsyncIterator[AsyncSession]:
    async with AsyncSessionLocal() as session:
        yield session


async def initialize_database() -> None:
    """Initialize database connection (with optional SQLite fallback) and create tables."""
    global engine, AsyncSessionLocal

    if engine.url.drivername.startswith("postgresql"):
        try:
            async with engine.begin() as connection:
                await connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
                await connection.run_sync(Base.metadata.create_all)
            return
        except Exception as exc:
            if not settings.auto_sqlite_fallback:
                raise
            logger.warning(
                "PostgreSQL unavailable (%s); falling back to local SQLite database.",
                exc,
            )
            await engine.dispose()
            fallback_url = "sqlite+aiosqlite:///./university_papers.db"
            engine = _create_engine(fallback_url)
            AsyncSessionLocal = async_sessionmaker(
                bind=engine,
                class_=AsyncSession,
                expire_on_commit=False,
                autoflush=False,
            )

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
