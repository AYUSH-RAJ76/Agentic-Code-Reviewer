from collections.abc import AsyncGenerator
from sqlalchemy.pool import NullPool

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings
from app.persistence.models import Base


settings = get_settings()


def normalize_database_url(database_url: str) -> str:
    """
    Normalize database URLs for SQLAlchemy async drivers.
    """

    if database_url.startswith("postgresql://"):
        return database_url.replace(
            "postgresql://",
            "postgresql+asyncpg://",
            1,
        )

    if database_url.startswith("postgres://"):
        return database_url.replace(
            "postgres://",
            "postgresql+asyncpg://",
            1,
        )

    if database_url.startswith("sqlite://"):
        return database_url.replace(
            "sqlite://",
            "sqlite+aiosqlite://",
            1,
        )

    return database_url


DATABASE_URL = normalize_database_url(
    settings.database_url
)


engine_kwargs: dict = {
    "echo": False,
}


if DATABASE_URL.startswith("postgresql+asyncpg://"):
    engine_kwargs.update(
        {
            "pool_pre_ping": True,
            "pool_recycle": 1800,
            "pool_size": 10,
            "max_overflow": 20,
        }
    )


engine = create_async_engine(
    DATABASE_URL,
    poolclass=NullPool,
    echo=False,
    connect_args=(
        {"timeout": 5, "command_timeout": 5}
        if DATABASE_URL.startswith("postgresql+asyncpg://")
        else {}
    ),
)


AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session


async def init_db() -> None:
    """
    Create all database tables.
    """

    # Import models so all model classes are registered
    # with Base.metadata.
    import app.persistence.models  # noqa: F401
    import app.persistence.jobs  # noqa: F401

    async with engine.begin() as connection:
        await connection.run_sync(
            Base.metadata.create_all
        )


async def check_database() -> bool:
    """
    Check database connectivity.
    """

    try:
        async with engine.connect() as connection:
            await connection.execute(
                text("SELECT 1")
            )

        return True

    except Exception:
        import logging

        logger = logging.getLogger(__name__)

        logger.exception(
            "Database connectivity check failed"
        )

        return False


async def dispose_database() -> None:
    """
    Dispose the database connection pool.
    """

    await engine.dispose()
