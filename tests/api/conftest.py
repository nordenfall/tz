from contextlib import asynccontextmanager
from functools import partial

import httpx
import pytest
from sqlalchemy.ext.asyncio import create_async_engine

from app.main import create_app
from tests.integration.test_credit_schema import credit_schema


@pytest.fixture
def credits_api(credit_schema, monkeypatch):
    @asynccontextmanager
    async def open_api():
        async with credit_schema() as (transaction, schema):
            # Set the isolated search path on every API connection, across commits.
            with monkeypatch.context() as patch:
                patch.setattr(
                    "app.main.create_async_engine",
                    partial(
                        create_async_engine,
                        connect_args={"server_settings": {"search_path": schema}},
                    ),
                )
                app = create_app()

            async with app.router.lifespan_context(app):
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app), base_url="http://test"
                ) as client:
                    yield client, transaction

    return open_api
