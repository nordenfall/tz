from contextlib import asynccontextmanager
from uuid import uuid4

import pytest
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
