from contextlib import asynccontextmanager
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.application.create_generation import CreateGeneration
from app.application.topup import TopUp

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"


@pytest.fixture
def generation_db(postgres_app):
    @asynccontextmanager
    async def open_db():
        async with postgres_app() as (app, schema):

            @asynccontextmanager
            async def unit_of_work():
                async with app.state.unit_of_work_factory() as uow:
                    await uow.session.execute(
                        text("SELECT set_config('search_path', :schema, true)"),
                        {"schema": schema},
                    )
                    yield uow

            def upgrade(connection):
                config = Config(ALEMBIC_INI)
                config.attributes["connection"] = connection
                command.upgrade(config, "head")

            async with unit_of_work() as uow:
                connection = await uow.session.connection()
                await connection.run_sync(upgrade)
                await uow.commit()

            yield TopUp(unit_of_work), CreateGeneration(unit_of_work), unit_of_work

    return open_db
