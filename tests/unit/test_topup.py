import asyncio
from decimal import Decimal
from types import TracebackType
from typing import Self
from unittest.mock import AsyncMock

import pytest
from pydantic import ValidationError

from app.application.topup import PaymentConflict, TopUp
from app.domain.credits import Account, CreditOperation


class FakeCreditWriter:
    def __init__(self) -> None:
        self.accounts: dict[str, Account] = {}
        self.operations: dict[str, CreditOperation] = {}

    def copy(self) -> Self:
        writer = type(self)()
        writer.accounts = self.accounts.copy()
        writer.operations = self.operations.copy()
        return writer

    async def find_topup(self, payment_id: str) -> CreditOperation | None:
        return self.operations.get(payment_id)

    async def lock_or_create_account(self, user_id: str) -> Account:
        return self.accounts.setdefault(user_id, Account(user_id=user_id))

    async def record_topup(self, operation: CreditOperation) -> CreditOperation | None:
        existing = self.operations.get(operation.payment_id)
        if existing is None:
            self.operations[operation.payment_id] = operation
        return existing

    async def save_account(self, account: Account) -> None:
        self.accounts[account.user_id] = account


class FakeUnitOfWork:
    def __init__(self, persisted: FakeCreditWriter) -> None:
        self._persisted = persisted

    async def __aenter__(self) -> Self:
        self.credits = self._persisted.copy()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self.rollback()

    async def commit(self) -> None:
        self._persisted.accounts.update(self.credits.accounts)
        self._persisted.operations.update(self.credits.operations)

    async def rollback(self) -> None:
        self.credits = self._persisted.copy()


@pytest.fixture
def topup():
    persisted = FakeCreditWriter()
    return TopUp(lambda: FakeUnitOfWork(persisted)), persisted


def test_account_adds_decimal_credits_exactly():
    account = Account(user_id="alice", balance=Decimal("10.25"))

    updated = account.credit(Decimal("0.10")).credit(Decimal("0.20"))

    assert updated.balance == Decimal("10.55")
    assert isinstance(updated.balance, Decimal)
    assert account.balance == Decimal("10.25")


def test_topup_creates_account_and_records_each_new_payment(topup):
    scenario, persisted = topup

    first = asyncio.run(scenario.execute("alice", "pay_101", Decimal("10.25")))
    assert persisted.accounts["alice"].balance == Decimal("10.25")
    assert persisted.operations == {"pay_101": first}
    assert (first.user_id, first.payment_id, first.amount, first.type) == (
        "alice",
        "pay_101",
        Decimal("10.25"),
        "topup",
    )

    second = asyncio.run(scenario.execute("alice", "pay_102", Decimal("10.25")))
    assert persisted.accounts["alice"].balance == Decimal("20.50")
    assert persisted.operations == {"pay_101": first, "pay_102": second}


@pytest.mark.parametrize("payment_seen_on_lookup", [True, False])
def test_topup_accepts_exact_repeat_with_numerically_equal_amount(
    topup, monkeypatch, payment_seen_on_lookup
):
    scenario, persisted = topup
    first = asyncio.run(scenario.execute("alice", "pay_101", Decimal("10.25")))
    if not payment_seen_on_lookup:
        monkeypatch.setattr(FakeCreditWriter, "find_topup", AsyncMock(return_value=None))

    repeated = asyncio.run(scenario.execute("alice", "pay_101", Decimal("10.250")))

    assert repeated == first
    assert persisted.accounts["alice"].balance == Decimal("10.25")
    assert persisted.operations == {"pay_101": first}


@pytest.mark.parametrize(
    ("user_id", "amount", "payment_seen_on_lookup"),
    [
        ("alice", Decimal("20.00"), True),
        ("bob", Decimal("10.25"), True),
        ("bob", Decimal("10.25"), False),
    ],
)
def test_topup_rejects_reuse_with_different_details(
    topup, monkeypatch, user_id, amount, payment_seen_on_lookup
):
    scenario, persisted = topup
    first = asyncio.run(scenario.execute("alice", "pay_101", Decimal("10.25")))
    if not payment_seen_on_lookup:
        monkeypatch.setattr(FakeCreditWriter, "find_topup", AsyncMock(return_value=None))

    with pytest.raises(PaymentConflict) as error:
        asyncio.run(scenario.execute(user_id, "pay_101", amount))

    assert error.value.payment_id == "pay_101"
    assert persisted.accounts == {"alice": Account(user_id="alice", balance=Decimal("10.25"))}
    assert persisted.operations == {"pay_101": first}


@pytest.mark.parametrize("amount", [Decimal("0"), Decimal("-1"), Decimal("10.257")])
def test_topup_rejects_invalid_amount_without_writes(topup, amount):
    scenario, persisted = topup

    with pytest.raises(ValidationError):
        asyncio.run(scenario.execute("alice", "pay_101", amount))

    assert persisted.accounts == {}
    assert persisted.operations == {}
