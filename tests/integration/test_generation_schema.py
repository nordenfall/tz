import asyncio
from contextlib import asynccontextmanager
from decimal import Decimal
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import insert, text
from sqlalchemy.exc import IntegrityError

from app.application.topup import TopUp
from app.infrastructure.postgres.credit_tables import GenerationRow, credit_operations


ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"
CREDIT_REVISION = "0001_credit_schema"
GENERATION_REVISION = "0002_generation_schema"
TOPUP_AMOUNT = Decimal("10.25")
PAYMENT_HISTORY = text(
    "SELECT id, user_id, type, payment_id, amount, created_at "
    "FROM credit_operations ORDER BY id"
)


@pytest.fixture
def generation_schema(postgres_app):
    @asynccontextmanager
    async def open_schema():
        async with postgres_app() as (app, schema):
            @asynccontextmanager
            async def unit_of_work():
                async with app.state.unit_of_work_factory() as uow:
                    await uow.session.execute(
                        text("SELECT set_config('search_path', :schema, true)"),
                        {"schema": schema},
                    )
                    yield uow

            async def upgrade(revision):
                def migrate(connection):
                    config = Config(ALEMBIC_INI)
                    config.attributes["connection"] = connection
                    command.upgrade(config, revision)

                async with unit_of_work() as uow:
                    connection = await uow.session.connection()
                    await connection.run_sync(migrate)
                    await uow.commit()

            await upgrade(CREDIT_REVISION)
            topup = TopUp(unit_of_work)
            await topup.execute("alice", "pay_101", TOPUP_AMOUNT)
            async with unit_of_work() as uow:
                original_payment = (await uow.session.execute(PAYMENT_HISTORY)).one()
            await upgrade(GENERATION_REVISION)

            yield unit_of_work, original_payment

    return open_schema


def test_upgrade_preserves_b2_balance_and_history(generation_schema):
    async def check():
        async with generation_schema() as (unit_of_work, original_payment):
            topup = TopUp(unit_of_work)
            await topup.execute("alice", "pay_101", TOPUP_AMOUNT)
            async with unit_of_work() as uow:
                balance = await uow.session.scalar(
                    text("SELECT balance FROM accounts WHERE user_id = 'alice'")
                )
                payment = (await uow.session.execute(PAYMENT_HISTORY)).one()
                generation_id = await uow.session.scalar(
                    text("SELECT generation_id FROM credit_operations WHERE payment_id = 'pay_101'")
                )
                assert balance == TOPUP_AMOUNT
                assert payment == original_payment
                assert generation_id is None

            await topup.execute("alice", "pay_102", Decimal("1.00"))
            async with unit_of_work() as uow:
                history = (await uow.session.execute(PAYMENT_HISTORY)).all()
                assert history[0] == original_payment
                assert [operation.payment_id for operation in history] == ["pay_101", "pay_102"]

    asyncio.run(check())


@pytest.mark.parametrize("operation_type", ["debit", "refund"])
def test_generation_operations_are_unique_per_type(generation_schema, operation_type):
    async def check():
        async with generation_schema() as (unit_of_work, _):
            async with unit_of_work() as uow:
                first = GenerationRow(user_id="alice", status="pending", cost=Decimal("10.25"))
                second = GenerationRow(user_id="alice", status="pending", cost=Decimal("10.00"))
                uow.session.add_all([first, second])
                await uow.session.flush()
                first_id = first.id
                await uow.session.execute(
                    insert(credit_operations),
                    [
                        {
                            "user_id": "alice",
                            "generation_id": first_id,
                            "type": "debit",
                            "amount": -first.cost,
                        },
                        {
                            "user_id": "alice",
                            "generation_id": first_id,
                            "type": "refund",
                            "amount": first.cost,
                        },
                        {
                            "user_id": "alice",
                            "generation_id": second.id,
                            "type": "debit",
                            "amount": -second.cost,
                        },
                    ],
                )
                await uow.commit()

            async with unit_of_work() as uow:
                saved = await uow.session.get(GenerationRow, first_id)
                assert saved is not None
                assert isinstance(saved.cost, Decimal)
                assert saved.cost == Decimal("10.25")
                assert saved.status == "pending"

            amount = Decimal("-10.25") if operation_type == "debit" else Decimal("10.25")
            with pytest.raises(IntegrityError, match="uq_credit_operations_generation_type") as exc:
                async with unit_of_work() as uow:
                    await uow.session.execute(
                        insert(credit_operations).values(
                            user_id="alice",
                            generation_id=first_id,
                            type=operation_type,
                            amount=amount,
                        )
                    )
            assert exc.value.orig.sqlstate == "23505"

    asyncio.run(check())


def test_operation_requires_existing_generation_when_linked(generation_schema):
    async def check():
        async with generation_schema() as (unit_of_work, _):
            with pytest.raises(IntegrityError, match="fk_credit_operations_generation") as exc:
                async with unit_of_work() as uow:
                    await uow.session.execute(
                        insert(credit_operations).values(
                            user_id="alice",
                            generation_id=-1,
                            type="debit",
                            amount=Decimal("-10.00"),
                        )
                    )
            assert exc.value.orig.sqlstate == "23503"

    asyncio.run(check())
