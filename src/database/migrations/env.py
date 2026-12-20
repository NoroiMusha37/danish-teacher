import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import Connection

from src.database.models import Base
from src.database.session import engine

fileConfig(context.config.config_file_name)


def run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


async def main() -> None:
    async with engine.connect() as connection:
        # Alembic itself is not async
        await connection.run_sync(run_migrations)
    await engine.dispose()


asyncio.run(main())
