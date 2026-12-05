import pytest

from app.persistence.database import (
    check_database,
    engine,
    init_db,
)


@pytest.mark.asyncio
async def test_database_health():

    await init_db()

    result = await check_database()

    assert result is True

    await engine.dispose()