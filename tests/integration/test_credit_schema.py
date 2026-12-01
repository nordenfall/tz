import asyncio
from contextlib import asynccontextmanager
from decimal import Decimal
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError


ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"
INSERT_ACCOUNT = text(
    "INSERT INTO accounts (user_id, balance) VALUES (:user_id, :balance)"
)
INSERT_PAYMENT = text(
    "INSERT INTO credit_operations (user_id, type, amount, payment_id) "
    "VALUES (:user_id, 'topup', :amount, :payment_id)"
)


def upgrade_to_head(connection):
    config = Config(ALEMBIC_INI)
    config.attributes["connection"] = connection
    command.upgrade(config, "head")


@pytest.fixture
def credit_schema(postgres_app):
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


def test_upgrade_preserves_exact_amounts_on_restart(credit_schema):
    async def check():
        async with credit_schema() as (transaction, _):
            amount = Decimal("10.25")
            async with transaction() as connection:
                await connection.execute(
                    INSERT_ACCOUNT, {"user_id": "alice", "balance": amount}
                )
                await connection.execute(
                    INSERT_PAYMENT,
                    {"user_id": "alice", "amount": amount, "payment_id": "pay_101"},
                )

            async with transaction() as connection:
                await connection.run_sync(upgrade_to_head)

            async with transaction() as connection:
                balance = await connection.scalar(text("SELECT balance FROM accounts"))
                operations = await connection.execute(
                    text("SELECT user_id, payment_id, amount FROM credit_operations")
                )
                operation = operations.one()
                assert isinstance(balance, Decimal)
                assert balance == amount
                assert isinstance(operation.amount, Decimal)
                assert operation == ("alice", "pay_101", amount)
                remaining = await connection.scalar(text("SELECT balance - 10 FROM accounts"))
                assert remaining == Decimal("0.25")

    asyncio.run(check())


def test_account_rejects_negative_balance(credit_schema):
    async def check():
        async with credit_schema() as (transaction, _):
            async with transaction() as connection:
                await connection.execute(
                    INSERT_ACCOUNT, {"user_id": "alice", "balance": Decimal("0.00")}
                )

            with pytest.raises(IntegrityError, match="ck_accounts_balance_nonnegative") as exc:
                async with transaction() as connection:
                    await connection.execute(
                        text("UPDATE accounts SET balance = :balance WHERE user_id = 'alice'"),
                        {"balance": Decimal("-0.01")},
                    )
            assert exc.value.orig.sqlstate == "23514"

    asyncio.run(check())


def test_payment_id_is_globally_unique(credit_schema):
    async def check():
        async with credit_schema() as (transaction, _):
            async with transaction() as connection:
                await connection.execute(
                    INSERT_ACCOUNT,
                    [
                        {"user_id": "alice", "balance": Decimal("10.25")},
                        {"user_id": "bob", "balance": Decimal("0.00")},
                    ],
                )
                await connection.execute(
                    INSERT_PAYMENT,
                    {"user_id": "alice", "amount": Decimal("10.25"), "payment_id": "pay_101"},
                )

            with pytest.raises(IntegrityError, match="uq_credit_operations_payment_id") as exc:
                async with transaction() as connection:
                    await connection.execute(
                        INSERT_PAYMENT,
                        {"user_id": "bob", "amount": Decimal("10.25"), "payment_id": "pay_101"},
                    )
            assert exc.value.orig.sqlstate == "23505"

    asyncio.run(check())


def test_history_index_orders_by_user_timestamp_and_id(credit_schema):
    async def check():
        async with credit_schema() as (transaction, schema):
            async with transaction() as connection:
                indexes = await connection.run_sync(
                    lambda sync_connection: inspect(sync_connection).get_indexes(
                        "credit_operations", schema=schema
                    )
                )
            history = next(
                index for index in indexes if index["name"] == "ix_credit_operations_history"
            )
            assert history["column_names"] == ["user_id", "created_at", "id"]
            assert history["column_sorting"] == {"created_at": ("desc",), "id": ("desc",)}

    asyncio.run(check())
