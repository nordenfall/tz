import asyncio
from contextlib import asynccontextmanager
from decimal import Decimal
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.application.topup import PaymentConflict, TopUp
from app.domain.credits import CreditOperation
from app.infrastructure.postgres.credit_writer import SqlAlchemyCreditWriter

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"


@pytest.fixture
def topup_db(postgres_app):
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

            def upgrade(sync_connection):
                config = Config(ALEMBIC_INI)
                config.attributes["connection"] = sync_connection
                command.upgrade(config, "head")

            async with unit_of_work() as uow:
                connection = await uow.session.connection()
                await connection.run_sync(upgrade)
                await uow.commit()

            yield TopUp(unit_of_work), unit_of_work

    return open_db


async def concurrent_topups(monkeypatch, topup, first, second):
    barrier = asyncio.Barrier(2)
    backend_pids = set()
    find_topup = SqlAlchemyCreditWriter.find_topup

    async def find_before_either_insert(writer, payment_id):
        operation = await find_topup(writer, payment_id)
        if operation is None:
            backend_pids.add(await writer._session.scalar(text("SELECT pg_backend_pid()")))
            await barrier.wait()
        return operation

    monkeypatch.setattr(SqlAlchemyCreditWriter, "find_topup", find_before_either_insert)
    results = await asyncio.wait_for(
        asyncio.gather(topup.execute(*first), topup.execute(*second), return_exceptions=True),
        timeout=10,
    )
    assert len(backend_pids) == 2
    return results


async def assert_state(unit_of_work, accounts, operations):
    async with unit_of_work() as uow:
        balances = await uow.session.execute(
            text("SELECT user_id, balance FROM accounts ORDER BY user_id")
        )
        history = await uow.session.execute(
            text("SELECT user_id, payment_id, amount, type FROM credit_operations ORDER BY id")
        )
        assert balances.all() == accounts
        assert history.all() == operations


@pytest.mark.parametrize("existing_account", [False, True], ids=["new-account", "existing-account"])
def test_concurrent_replay_credits_once(topup_db, monkeypatch, existing_account):
    async def check():
        async with topup_db() as (topup, unit_of_work):
            initial_balance = Decimal("0.00")
            history = []
            if existing_account:
                initial_balance = Decimal("3.50")
                await topup.execute("alice", "seed", initial_balance)
                history.append(("alice", "seed", initial_balance, "topup"))

            amount = Decimal("10.25")
            results = await concurrent_topups(
                monkeypatch,
                topup,
                ("alice", "pay_101", amount),
                ("alice", "pay_101", Decimal("10.250")),
            )
            operation = CreditOperation(user_id="alice", payment_id="pay_101", amount=amount)
            assert results == [operation, operation]
            assert await topup.execute("alice", "pay_101", amount) == operation
            history.append(("alice", "pay_101", amount, "topup"))
            await assert_state(unit_of_work, [("alice", initial_balance + amount)], history)

    asyncio.run(check())


@pytest.mark.parametrize(
    ("second_user", "second_amount"),
    [("bob", Decimal("10.25")), ("alice", Decimal("10.26"))],
    ids=["different-user", "different-amount"],
)
def test_concurrent_conflict_rolls_back(topup_db, monkeypatch, second_user, second_amount):
    async def check():
        async with topup_db() as (topup, unit_of_work):
            results = await concurrent_topups(
                monkeypatch,
                topup,
                ("alice", "pay_101", Decimal("10.25")),
                (second_user, "pay_101", second_amount),
            )
            winners = [result for result in results if isinstance(result, CreditOperation)]
            assert len(winners) == 1, results
            winner = winners[0]
            conflict = next(result for result in results if result is not winner)
            assert isinstance(conflict, PaymentConflict)
            assert conflict.payment_id == "pay_101"
            await assert_state(
                unit_of_work,
                [(winner.user_id, winner.amount)],
                [(winner.user_id, "pay_101", winner.amount, "topup")],
            )

    asyncio.run(check())
