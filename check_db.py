import asyncio

from app.persistence.database import (
    check_database,
    init_db,
    dispose_database,
)

async def main():
    try:
        database_ok = await check_database()
        print("database_ok =", database_ok)

        if not database_ok:
            print("Database connection failed. Check your .env settings.")
            return

        await init_db()
        print("Database tables initialized successfully.")

    finally:
        await dispose_database()

if __name__ == "__main__":
    asyncio.run(main())
