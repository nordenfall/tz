import asyncio
from contextlib import nullcontext

import pytest
from sqlalchemy import Column, Integer, MetaData, Table, select
from sqlalchemy.schema import CreateTable


async def create_probe_table(session_factory, schema):
    table = Table(
        "transaction_probe",
        MetaData(),
        Column("id", Integer, primary_key=True),
        schema=schema,
    )
    async with session_factory.begin() as session:
        await session.execute(CreateTable(table))
    return table


def test_unit_of_work_commit(postgres_app):
    async def check():
        async with postgres_app() as (app, schema):
            session_factory = app.state.session_factory
            table = await create_probe_table(session_factory, schema)

            async with session_factory() as reader:
                async with app.state.unit_of_work_factory() as uow:
                    await uow.session.execute(table.insert().values(id=1))
                    assert (await reader.scalars(select(table.c.id))).all() == []
                    await uow.commit()

                assert (await reader.scalars(select(table.c.id))).all() == [1]

    asyncio.run(check())


@pytest.mark.parametrize("exit_mode", ["explicit_rollback", "exception", "no_commit"])
def test_unit_of_work_rollback(postgres_app, exit_mode):
    async def check():
        async with postgres_app() as (app, schema):
            session_factory = app.state.session_factory
            table = await create_probe_table(session_factory, schema)
            expected_exit = (
                pytest.raises(RuntimeError, match="abort transaction")
                if exit_mode == "exception"
                else nullcontext()
            )

            async with session_factory() as reader:
                with expected_exit:
                    async with app.state.unit_of_work_factory() as uow:
                        await uow.session.execute(table.insert().values(id=1))
                        assert (await reader.scalars(select(table.c.id))).all() == []
                        if exit_mode == "exception":
                            raise RuntimeError("abort transaction")
                        if exit_mode == "explicit_rollback":
                            await uow.rollback()
                            assert (await uow.session.scalars(select(table.c.id))).all() == []

                assert (await reader.scalars(select(table.c.id))).all() == []

    asyncio.run(check())
