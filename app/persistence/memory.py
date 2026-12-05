from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.persistence.models import Memory


class PersistentMemoryService:
    """
    Persistent memory service for repository-specific
    engineering knowledge.
    """

    def __init__(self, session: AsyncSession):
        self.session = session

    async def delete_stale_memories(
        self,
        retention_days: int,
        min_confidence: float = 0.70,
    ) -> int:
        """
        Delete old memories whose confidence is below
        the configured retention threshold.
        """

        if retention_days <= 0:
            return 0

        cutoff = datetime.now(timezone.utc) - timedelta(
            days=retention_days
        )

        result = await self.session.execute(
            delete(Memory)
            .where(
                Memory.created_at < cutoff,
                Memory.confidence < min_confidence,
            )
            .execution_options(
                synchronize_session=False
            )
        )

        await self.session.commit()

        return result.rowcount

    async def save_memory(
        self,
        owner: str,
        repo: str,
        category: str,
        content: str,
        source_review_id: int | None = None,
        confidence: float = 1.0,
    ) -> Memory:
        """
        Store a new repository-specific memory.
        """

        memory = Memory(
            owner=owner,
            repo=repo,
            category=category,
            content=content,
            source_review_id=source_review_id,
            confidence=confidence,
        )

        self.session.add(memory)

        await self.session.commit()
        await self.session.refresh(memory)

        return memory

    async def get_memory(
        self,
        memory_id: int,
    ) -> Memory | None:
        """
        Retrieve one memory by ID.
        """

        query = select(Memory).where(
            Memory.id == memory_id
        )

        result = await self.session.execute(query)

        return result.scalar_one_or_none()

    async def list_memories(
        self,
        owner: str,
        repo: str,
        category: str | None = None,
        limit: int = 20,
    ) -> list[Memory]:
        """
        Retrieve memories for a repository.
        """

        if limit <= 0:
            return []

        conditions = [
            Memory.owner == owner,
            Memory.repo == repo,
        ]

        if category is not None:
            conditions.append(
                Memory.category == category
            )

        query = (
            select(Memory)
            .where(*conditions)
            .order_by(Memory.created_at.desc())
            .limit(limit)
        )

        result = await self.session.execute(query)

        return list(result.scalars().all())

    async def search_memories(
        self,
        owner: str,
        repo: str,
        query_text: str,
        category: str | None = None,
        limit: int = 10,
    ) -> list[Memory]:
        """
        Search repository memories using simple SQL text matching.

        This is intentionally lightweight.
        Semantic/vector memory will be added later.
        """

        if limit <= 0:
            return []

        if not query_text.strip():
            return []

        search_pattern = f"%{query_text.strip()}%"

        conditions = [
            Memory.owner == owner,
            Memory.repo == repo,
            Memory.content.ilike(search_pattern),
        ]

        if category is not None:
            conditions.append(
                Memory.category == category
            )

        query = (
            select(Memory)
            .where(*conditions)
            .order_by(Memory.created_at.desc())
            .limit(limit)
        )

        result = await self.session.execute(query)

        return list(result.scalars().all())

    async def build_memory_context(
        self,
        owner: str,
        repo: str,
        limit: int = 10,
    ) -> str:
        """
        Retrieve repository memories and convert them
        into compact context for the AI reviewer.
        """

        memories = await self.list_memories(
            owner=owner,
            repo=repo,
            limit=limit,
        )

        if not memories:
            return "No persistent engineering memories are available."

        lines = [
            "Persistent engineering memories:"
        ]

        for memory in memories:
            lines.append(
                f"- [{memory.category}] "
                f"{memory.content} "
                f"(confidence: {memory.confidence:.2f})"
            )

        return "\n".join(lines)

    async def delete_memory(
        self,
        memory_id: int,
    ) -> bool:
        """
        Delete a memory by ID.

        Returns True when a memory was deleted.
        """

        result = await self.session.execute(
            delete(Memory).where(
                Memory.id == memory_id
            )
        )

        await self.session.commit()

        return result.rowcount > 0