import asyncio
from decimal import Decimal

import pytest
from sqlalchemy import text

from app.application import create_generation as creation
from app.application.complete_generation import CompleteGeneration
from app.domain.generations import GenerationNotFound, GenerationResultConflict
from app.infrastructure.postgres.generation_writer import SqlAlchemyGenerationWriter
from app.infrastructure.postgres.unit_of_work import SqlAlchemyUnitOfWork


INITIAL_BALANCE = Decimal("10.25")
SAVED_COST = Decimal("7.35")


async def seed_generation(topup, create_generation, monkeypatch):
    await topup.execute("alice", "seed", INITIAL_BALANCE)
    with monkeypatch.context() as patch:
        patch.setattr(creation, "GENERATION_COST", SAVED_COST)
        return await create_generation.execute("alice")


async def assert_state(session, generation_id, *, status, refunded):
    generation = await session.execute(text("SELECT id, user_id, cost, status FROM generations"))
    balance = await session.scalar(text("SELECT balance FROM accounts WHERE user_id = 'alice'"))
    history = await session.execute(
        text(
            "SELECT user_id, type, amount, payment_id, generation_id "
            "FROM credit_operations ORDER BY id"
        )
    )
    operations = [
        ("alice", "topup", INITIAL_BALANCE, "seed", None),
        ("alice", "debit", -SAVED_COST, None, generation_id),
    ]
    if refunded:
        operations.append(("alice", "refund", SAVED_COST, None, generation_id))

    assert generation.all() == [(generation_id, "alice", SAVED_COST, status)]
    assert balance == (INITIAL_BALANCE if refunded else INITIAL_BALANCE - SAVED_COST)
    assert history.all() == operations


def test_failed_generation_refunds_its_saved_cost(generation_db, monkeypatch):
    async def check():
        async with generation_db() as (topup, create, unit_of_work):
            generation = await seed_generation(topup, create, monkeypatch)

            completed = await CompleteGeneration(unit_of_work).execute(generation.id, ok=False)

            assert completed.status == "failed"
            async with unit_of_work() as uow:
                await assert_state(uow.session, generation.id, status="failed", refunded=True)

    asyncio.run(check())


def test_successful_completion_and_repeat_preserve_debit(generation_db, monkeypatch):
    async def check():
        async with generation_db() as (topup, create, unit_of_work):
            generation = await seed_generation(topup, create, monkeypatch)
            complete = CompleteGeneration(unit_of_work)

            completed = await complete.execute(generation.id, ok=True)
            assert completed.status == "done"
            assert await complete.execute(generation.id, ok=True) == completed
            with pytest.raises(GenerationResultConflict):
                await complete.execute(generation.id, ok=False)
            with pytest.raises(GenerationNotFound):
                await complete.execute(generation.id + 1, ok=True)

            async with unit_of_work() as uow:
                await assert_state(uow.session, generation.id, status="done", refunded=False)

    asyncio.run(check())


def test_completion_rolls_back_status_balance_and_refund_on_failure(generation_db, monkeypatch):
    async def check():
        async with generation_db() as (topup, create, unit_of_work):
            generation = await seed_generation(topup, create, monkeypatch)
            complete = CompleteGeneration(unit_of_work)

            async def fail_before_commit(uow):
                await assert_state(uow.session, generation.id, status="failed", refunded=True)
                raise RuntimeError("completion commit failed")

            with monkeypatch.context() as patch:
                patch.setattr(SqlAlchemyUnitOfWork, "commit", fail_before_commit)
                with pytest.raises(RuntimeError, match="completion commit failed"):
                    await complete.execute(generation.id, ok=False)

            async with unit_of_work() as uow:
                await assert_state(uow.session, generation.id, status="pending", refunded=False)

            assert (await complete.execute(generation.id, ok=False)).status == "failed"
            async with unit_of_work() as uow:
                await assert_state(uow.session, generation.id, status="failed", refunded=True)

    asyncio.run(check())


def test_overlapping_failures_refund_once(generation_db, monkeypatch):
    async def check():
        async with generation_db() as (topup, create, unit_of_work):
            generation = await seed_generation(topup, create, monkeypatch)
            complete = CompleteGeneration(unit_of_work)
            loop = asyncio.get_running_loop()
            first_locked = loop.create_future()
            second_connected = loop.create_future()
            release_first = asyncio.Event()
            lock = SqlAlchemyGenerationWriter.lock

            async def observe_lock(writer, generation_id):
                pid = await writer._session.scalar(text("SELECT pg_backend_pid()"))
                if first_locked.done():
                    second_connected.set_result(pid)
                    return await lock(writer, generation_id)

                locked = await lock(writer, generation_id)
                first_locked.set_result(pid)
                await release_first.wait()
                return locked

            monkeypatch.setattr(SqlAlchemyGenerationWriter, "lock", observe_lock)
            async with asyncio.timeout(10):
                async with asyncio.TaskGroup() as requests:
                    first = requests.create_task(complete.execute(generation.id, ok=False))
                    first_pid = await first_locked
                    second = requests.create_task(complete.execute(generation.id, ok=False))
                    second_pid = await second_connected
                    assert first_pid != second_pid

                    # Confirm that PostgreSQL is blocking the second request on the first lock.
                    async with unit_of_work() as observer:
                        while first_pid not in await observer.session.scalar(
                            text("SELECT pg_blocking_pids(:pid)"), {"pid": second_pid}
                        ):
                            await asyncio.sleep(0.01)
                    release_first.set()

            assert first.result().status == "failed"
            assert second.result() == first.result()
            async with unit_of_work() as uow:
                await assert_state(uow.session, generation.id, status="failed", refunded=True)

    asyncio.run(check())
