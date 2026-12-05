import pytest
from sqlalchemy import text

from app.persistence.database import AsyncSessionLocal, engine, init_db


@pytest.mark.asyncio
async def test_database_initialization():
    await init_db()

    async with AsyncSessionLocal() as session:
        result = await session.execute(text("SELECT 1"))
        assert result.scalar_one() == 1

    await engine.dispose()