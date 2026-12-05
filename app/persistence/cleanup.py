from app.persistence.database import AsyncSessionLocal
from app.persistence.memory import PersistentMemoryService
from app.persistence.repositories import ReviewRepository


async def run_retention_cleanup(
    *,
    review_retention_days: int,
    memory_retention_days: int,
    memory_min_confidence: float,
) -> dict[str, int]:

    async with AsyncSessionLocal() as session:

        review_repository = ReviewRepository(session)

        deleted_reviews = (
            await review_repository.delete_old_reviews(
                retention_days=review_retention_days,
            )
        )

    async with AsyncSessionLocal() as session:

        memory_service = PersistentMemoryService(session)

        deleted_memories = (
            await memory_service.delete_stale_memories(
                retention_days=memory_retention_days,
                min_confidence=memory_min_confidence,
            )
        )

    return {
        "deleted_reviews": deleted_reviews,
        "deleted_memories": deleted_memories,
    }