import asyncio

from sqlalchemy.ext.asyncio import AsyncEngine

from database.models import Base
from database.session import get_engine


async def initialize_tables(engine: AsyncEngine | None = None) -> None:
    """Create missing tables. Existing tables require separate migrations."""
    async with (engine or get_engine()).begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def main() -> None:
    engine = get_engine()
    try:
        await initialize_tables(engine)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
