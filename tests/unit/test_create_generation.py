import asyncio
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.application.create_generation import CreateGeneration
from app.application.ports import CreateGenerationUnitOfWork, CreditWriter, GenerationWriter
from app.domain.credits import Account, GenerationDebit, InsufficientCredits
from app.domain.generations import Generation


@pytest.fixture
def unit_of_work():
    uow = MagicMock(spec=CreateGenerationUnitOfWork)
    uow.__aenter__.return_value = uow
    uow.credits = AsyncMock(spec=CreditWriter)
    uow.generations = AsyncMock(spec=GenerationWriter)
    return uow


@pytest.mark.parametrize(
    ("starting_balance", "remaining"),
    [(Decimal("10.25"), Decimal("0.25")), (Decimal("10.00"), Decimal("0.00"))],
)
def test_create_generation_records_pending_generation_and_debit(
    unit_of_work, starting_balance, remaining
):
    cost = Decimal("10.00")
    generation = Generation(id=1, user_id="alice", cost=cost)
    unit_of_work.credits.lock_or_create_account.return_value = Account(
        user_id="alice", balance=starting_balance
    )
    unit_of_work.generations.add_pending.return_value = generation

    assert asyncio.run(CreateGeneration(lambda: unit_of_work).execute("alice")) == generation

    unit_of_work.credits.lock_or_create_account.assert_awaited_once_with("alice")
    unit_of_work.credits.save_account.assert_awaited_once_with(
        Account(user_id="alice", balance=remaining)
    )
    unit_of_work.generations.add_pending.assert_awaited_once_with("alice", cost)
    unit_of_work.credits.record_debit.assert_awaited_once_with(
        GenerationDebit(user_id="alice", generation_id=1, amount=cost)
    )
    unit_of_work.commit.assert_awaited_once_with()


def test_create_generation_rejects_insufficient_credits_before_writes(unit_of_work):
    unit_of_work.credits.lock_or_create_account.return_value = Account(
        user_id="alice", balance=Decimal("9.99")
    )

    with pytest.raises(InsufficientCredits):
        asyncio.run(CreateGeneration(lambda: unit_of_work).execute("alice"))

    unit_of_work.credits.save_account.assert_not_awaited()
    unit_of_work.generations.add_pending.assert_not_awaited()
    unit_of_work.credits.record_debit.assert_not_awaited()
    unit_of_work.commit.assert_not_awaited()
