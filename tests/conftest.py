from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.schema import CreateSchema, DropSchema

from app.config import Settings
from app.main import create_app


@pytest.fixture
def postgres_app():
    @asynccontextmanager
    async def isolated_app():
        if not Settings().database_url:
            pytest.skip("DATABASE_URL is required for PostgreSQL integration tests")

        app = create_app()
        schema = f"test_{uuid4().hex}"
        async with app.router.lifespan_context(app):
            session_factory = app.state.session_factory
            async with session_factory.begin() as session:
                await session.execute(CreateSchema(schema))
            try:
                yield app, schema
            finally:
                async with session_factory.begin() as session:
                    await session.execute(DropSchema(schema, cascade=True))

    return isolated_app


@pytest.fixture
def upgrade_to_head():
    def upgrade(connection):
        config = Config(Path(__file__).resolve().parents[1] / "alembic.ini")
        config.attributes["connection"] = connection
        command.upgrade(config, "head")

    return upgrade


@pytest.fixture
def credit_schema(postgres_app, upgrade_to_head):
    @asynccontextmanager
    async def open_schema():
        async with postgres_app() as (app, schema):
            session_factory = app.state.session_factory

            @asynccontextmanager
            async def transaction():
                async with session_factory.begin() as session:
                    await session.execute(
                        text("SELECT set_config('search_path', :schema, true)"),
                        {"schema": schema},
                    )
                    yield await session.connection()

            async with transaction() as connection:
                await connection.run_sync(upgrade_to_head)
            yield transaction, schema

    return open_schema
