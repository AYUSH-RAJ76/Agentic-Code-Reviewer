from sqlalchemy import delete

from app.persistence.database import (
    AsyncSessionLocal,
    engine,
    init_db,
)
from app.persistence.memory import (
    PersistentMemoryService,
)
from app.persistence.models import Memory


async def setup_database():
    await init_db()

    async with AsyncSessionLocal() as session:
        await session.execute(
            delete(Memory)
        )
        await session.commit()


async def teardown_database():
    await engine.dispose()


async def test_save_memory():

    await setup_database()

    try:
        async with AsyncSessionLocal() as session:

            service = PersistentMemoryService(
                session
            )

            memory = await service.save_memory(
                owner="ayush",
                repo="demo",
                category="security",
                content=(
                    "Repository frequently "
                    "constructs raw SQL queries."
                ),
                confidence=0.95,
            )

            assert memory.id is not None
            assert memory.owner == "ayush"
            assert memory.repo == "demo"
            assert memory.category == "security"
            assert memory.confidence == 0.95

    finally:
        await teardown_database()


async def test_get_memory():

    await setup_database()

    try:
        async with AsyncSessionLocal() as session:

            service = PersistentMemoryService(
                session
            )

            created = await service.save_memory(
                owner="ayush",
                repo="demo",
                category="bug",
                content="Null values need validation.",
            )

            memory = await service.get_memory(
                created.id
            )

            assert memory is not None
            assert memory.id == created.id
            assert memory.content == (
                "Null values need validation."
            )

    finally:
        await teardown_database()


async def test_list_memories():

    await setup_database()

    try:
        async with AsyncSessionLocal() as session:

            service = PersistentMemoryService(
                session
            )

            await service.save_memory(
                owner="ayush",
                repo="demo",
                category="security",
                content="Use parameterized SQL.",
            )

            await service.save_memory(
                owner="ayush",
                repo="demo",
                category="performance",
                content="Avoid unnecessary database calls.",
            )

            memories = await service.list_memories(
                owner="ayush",
                repo="demo",
            )

            assert len(memories) == 2

    finally:
        await teardown_database()


async def test_list_memories_by_category():

    await setup_database()

    try:
        async with AsyncSessionLocal() as session:

            service = PersistentMemoryService(
                session
            )

            await service.save_memory(
                owner="ayush",
                repo="demo",
                category="security",
                content="Use parameterized SQL.",
            )

            await service.save_memory(
                owner="ayush",
                repo="demo",
                category="performance",
                content="Avoid repeated API calls.",
            )

            memories = await service.list_memories(
                owner="ayush",
                repo="demo",
                category="security",
            )

            assert len(memories) == 1
            assert memories[0].category == "security"

    finally:
        await teardown_database()


async def test_search_memories():

    await setup_database()

    try:
        async with AsyncSessionLocal() as session:

            service = PersistentMemoryService(
                session
            )

            await service.save_memory(
                owner="ayush",
                repo="demo",
                category="security",
                content=(
                    "Use parameterized SQL queries "
                    "to prevent SQL injection."
                ),
            )

            await service.save_memory(
                owner="ayush",
                repo="demo",
                category="performance",
                content=(
                    "Avoid unnecessary database calls."
                ),
            )

            memories = await service.search_memories(
                owner="ayush",
                repo="demo",
                query_text="SQL",
            )

            assert len(memories) == 1
            assert memories[0].category == "security"

    finally:
        await teardown_database()


async def test_delete_memory():

    await setup_database()

    try:
        async with AsyncSessionLocal() as session:

            service = PersistentMemoryService(
                session
            )

            memory = await service.save_memory(
                owner="ayush",
                repo="demo",
                category="style",
                content="Use descriptive function names.",
            )

            deleted = await service.delete_memory(
                memory.id
            )

            assert deleted is True

            result = await service.get_memory(
                memory.id
            )

            assert result is None

    finally:
        await teardown_database()


async def test_delete_nonexistent_memory():

    await setup_database()

    try:
        async with AsyncSessionLocal() as session:

            service = PersistentMemoryService(
                session
            )

            deleted = await service.delete_memory(
                999999
            )

            assert deleted is False

    finally:
        await teardown_database()