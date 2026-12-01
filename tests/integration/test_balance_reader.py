import asyncio
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.get_balance import GetBalance
from app.application.ports import BalanceCursor, BalanceOperation, BalancePage
from app.infrastructure.postgres.balance_reader import SqlAlchemyBalanceReader
from tests.integration.test_credit_schema import credit_schema


OLDER = datetime(2026, 12, 1, tzinfo=UTC)
NEWER = datetime(2026, 12, 2, tzinfo=UTC)


@pytest.mark.parametrize("account_exists", [False, True], ids=["missing-account", "empty-account"])
def test_empty_history(credit_schema, account_exists):
    async def check():
        async with credit_schema() as (transaction, _):
            async with transaction() as connection:
                if account_exists:
                    await connection.execute(text("INSERT INTO accounts (user_id) VALUES ('alice')"))
                async with AsyncSession(bind=connection) as session:
                    page = await GetBalance(SqlAlchemyBalanceReader(session)).execute("alice")

                assert page == BalancePage(Decimal("0.00"), (), None)
                assert await connection.scalar(text("SELECT count(*) FROM accounts")) == int(
                    account_exists
                )

    asyncio.run(check())


def test_balance_and_history_use_one_statement_for_one_user(credit_schema):
    async def check():
        async with credit_schema() as (transaction, _):
            async with transaction() as connection:
                await connection.execute(
                    text("INSERT INTO accounts (user_id, balance) VALUES ('alice', 10.25), ('bob', 3.50)")
                )
                await connection.execute(
                    text(
                        "INSERT INTO credit_operations (id, user_id, type, amount, payment_id, created_at) "
                        "VALUES (1, 'alice', 'topup', 10.25, 'alice-pay', :older), "
                        "(2, 'bob', 'topup', 3.50, 'bob-pay', :newer)"
                    ),
                    {"older": OLDER, "newer": NEWER},
                )
                statements = []

                def record_statement(conn, cursor, statement, parameters, context, executemany):
                    statements.append(statement)

                event.listen(connection.sync_connection, "before_cursor_execute", record_statement)
                try:
                    async with AsyncSession(bind=connection) as session:
                        get_balance = GetBalance(SqlAlchemyBalanceReader(session))
                        page = await get_balance.execute("alice", limit=1)
                finally:
                    event.remove(connection.sync_connection, "before_cursor_execute", record_statement)

                assert len(statements) == 1
                assert page == BalancePage(
                    Decimal("10.25"),
                    (BalanceOperation(1, OLDER, "topup", Decimal("10.25"), "alice-pay"),),
                    None,
                )
                assert isinstance(page.balance, Decimal)
                assert isinstance(page.operations[0].amount, Decimal)

    asyncio.run(check())


def test_cursor_paginates_operations_with_same_timestamp(credit_schema):
    async def check():
        async with credit_schema() as (transaction, _):
            async with transaction() as connection:
                await connection.execute(
                    text("INSERT INTO accounts (user_id, balance) VALUES ('alice', 5), ('bob', 1)")
                )
                await connection.execute(
                    text(
                        "INSERT INTO credit_operations (id, user_id, type, amount, payment_id, created_at) "
                        "VALUES (1, 'alice', 'topup', 1, 'pay-1', :newer), "
                        "(2, 'alice', 'topup', 1, 'pay-2', :newer), "
                        "(3, 'alice', 'topup', 1, 'pay-3', :newer), "
                        "(4, 'bob', 'topup', 1, 'pay-4', :older), "
                        "(5, 'alice', 'topup', 1, 'pay-5', :older), "
                        "(6, 'alice', 'topup', 1, 'pay-6', :older)"
                    ),
                    {"older": OLDER, "newer": NEWER},
                )
                async with AsyncSession(bind=connection) as session:
                    get_balance = GetBalance(SqlAlchemyBalanceReader(session))
                    first = await get_balance.execute("alice", limit=2)
                    assert [operation.id for operation in first.operations] == [3, 2]
                    assert first.next_cursor == BalanceCursor(NEWER, 2)

                    second = await get_balance.execute("alice", limit=2, cursor=first.next_cursor)
                    assert [operation.id for operation in second.operations] == [1, 6]
                    assert second.next_cursor == BalanceCursor(OLDER, 6)

                    last = await get_balance.execute("alice", limit=2, cursor=second.next_cursor)
                    assert [operation.id for operation in last.operations] == [5]
                    assert last.next_cursor is None

                    exhausted = await get_balance.execute("alice", cursor=BalanceCursor(OLDER, 5))
                    assert exhausted == BalancePage(Decimal("5.00"), (), None)
                    assert first.balance == second.balance == last.balance == Decimal("5.00")

    asyncio.run(check())
