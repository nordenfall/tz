import asyncio
from decimal import Decimal

import pytest
from sqlalchemy import text

from app.domain.credits import InsufficientCredits
from app.infrastructure.postgres.generation_writer import SqlAlchemyGenerationWriter


async def assert_state(unit_of_work, *, balance, generations, operations):
    async with unit_of_work() as uow:
        accounts = await uow.session.execute(text("SELECT user_id, balance FROM accounts"))
        saved = await uow.session.execute(text("SELECT id, user_id, cost, status FROM generations"))
        history = await uow.session.execute(
            text(
                "SELECT user_id, type, amount, payment_id, generation_id "
                "FROM credit_operations ORDER BY id"
            )
        )
        assert accounts.all() == ([] if balance is None else [("alice", balance)])
        assert saved.all() == generations
        assert history.all() == operations


def test_create_generation_persists_pending_generation_and_exact_debit(generation_db):
    async def check():
        async with generation_db() as (topup, create_generation, unit_of_work):
            await topup.execute("alice", "seed", Decimal("10.25"))

            generation = await create_generation.execute("alice")

            assert generation.status == "pending"
            assert generation.cost == Decimal("10.00")
            await assert_state(
                unit_of_work,
                balance=Decimal("0.25"),
                generations=[(generation.id, "alice", Decimal("10.00"), "pending")],
                operations=[
                    ("alice", "topup", Decimal("10.25"), "seed", None),
                    ("alice", "debit", Decimal("-10.00"), None, generation.id),
                ],
            )

    asyncio.run(check())


@pytest.mark.parametrize("balance", [Decimal("9.99"), None], ids=["low-balance", "no-account"])
def test_create_generation_rejects_insufficient_credits(generation_db, balance):
    async def check():
        async with generation_db() as (topup, create_generation, unit_of_work):
            operations = []
            if balance is not None:
                await topup.execute("alice", "seed", balance)
                operations.append(("alice", "topup", balance, "seed", None))

            with pytest.raises(InsufficientCredits):
                await create_generation.execute("alice")

            await assert_state(unit_of_work, balance=balance, generations=[], operations=operations)

    asyncio.run(check())


def test_create_generation_rolls_back_after_generation_save_fails(generation_db, monkeypatch):
    add_pending = SqlAlchemyGenerationWriter.add_pending

    async def fail_after_insert(writer, user_id, cost):
        await add_pending(writer, user_id, cost)
        balance = await writer._session.scalar(
            text("SELECT balance FROM accounts WHERE user_id = 'alice'")
        )
        assert balance == Decimal("0.25")
        raise RuntimeError("generation save failed")

    monkeypatch.setattr(SqlAlchemyGenerationWriter, "add_pending", fail_after_insert)

    async def check():
        async with generation_db() as (topup, create_generation, unit_of_work):
            await topup.execute("alice", "seed", Decimal("10.25"))

            with pytest.raises(RuntimeError, match="generation save failed"):
                await create_generation.execute("alice")

            await assert_state(
                unit_of_work,
                balance=Decimal("10.25"),
                generations=[],
                operations=[("alice", "topup", Decimal("10.25"), "seed", None)],
            )

    asyncio.run(check())
