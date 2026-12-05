from datetime import timedelta

import pytest
from sqlalchemy import delete

from app.persistence.database import (
    AsyncSessionLocal,
    engine,
    init_db,
)
from app.persistence.memory import PersistentMemoryService
from app.persistence.models import Memory


@pytest.mark.asyncio
async def test_delete_stale_low_confidence_memories():

    await init_db()

    async with AsyncSessionLocal() as session:

        # Clean up test data from previous test runs.
        await session.execute(
            delete(Memory).where(
                Memory.owner == "cleanup-owner",
                Memory.repo == "cleanup-repo",
            )
        )

        await session.commit()

        service = PersistentMemoryService(session)

        old_low_confidence = await service.save_memory(
            owner="cleanup-owner",
            repo="cleanup-repo",
            category="security",
            content="Old low confidence memory",
            confidence=0.40,
        )

        old_low_confidence.created_at -= timedelta(
            days=200
        )

        old_high_confidence = await service.save_memory(
            owner="cleanup-owner",
            repo="cleanup-repo",
            category="security",
            content="Old high confidence memory",
            confidence=0.95,
        )

        old_high_confidence.created_at -= timedelta(
            days=200
        )

        recent_low_confidence = await service.save_memory(
            owner="cleanup-owner",
            repo="cleanup-repo",
            category="security",
            content="Recent low confidence memory",
            confidence=0.40,
        )

        await session.commit()

        deleted = await service.delete_stale_memories(
            retention_days=180,
            min_confidence=0.70,
        )

        assert deleted == 1

        assert (
            await service.get_memory(
                old_low_confidence.id
            )
        ) is None

        assert (
            await service.get_memory(
                old_high_confidence.id
            )
        ) is not None

        assert (
            await service.get_memory(
                recent_low_confidence.id
            )
        ) is not None

    await engine.dispose()