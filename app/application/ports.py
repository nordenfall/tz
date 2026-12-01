from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from types import TracebackType
from typing import Protocol, Self

from app.domain.credits import Account, CreditOperation, GenerationDebit
from app.domain.generations import Generation


class UnitOfWork(Protocol):
    """Owns a transaction that must be committed explicitly."""

    async def __aenter__(self) -> Self: ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...

    async def commit(self) -> None: ...

    async def rollback(self) -> None: ...


class CreditWriter(Protocol):
    async def find_topup(self, payment_id: str) -> CreditOperation | None: ...

    async def lock_or_create_account(self, user_id: str) -> Account:
        """Return the account locked for updates, creating it at zero if needed."""
        ...

    async def record_topup(self, operation: CreditOperation) -> CreditOperation | None:
        """Insert the operation or return the existing one without aborting the transaction."""
        ...

    async def save_account(self, account: Account) -> None: ...

    async def record_debit(self, operation: GenerationDebit) -> None: ...


class TopUpUnitOfWork(UnitOfWork, Protocol):
    @property
    def credits(self) -> CreditWriter:
        """Use the same transaction for account and operation writes."""
        ...


class GenerationWriter(Protocol):
    async def add_pending(self, user_id: str, cost: Decimal) -> Generation: ...


class CreateGenerationUnitOfWork(UnitOfWork, Protocol):
    @property
    def credits(self) -> CreditWriter: ...

    @property
    def generations(self) -> GenerationWriter: ...


@dataclass(frozen=True)
class BalanceCursor:
    created_at: datetime
    id: int


@dataclass(frozen=True)
class BalanceOperation:
    id: int
    created_at: datetime
    type: str
    amount: Decimal
    payment_id: str | None


@dataclass(frozen=True)
class BalancePage:
    balance: Decimal
    operations: tuple[BalanceOperation, ...]
    next_cursor: BalanceCursor | None


class BalanceReader(Protocol):
    async def read(
        self, user_id: str, *, limit: int, cursor: BalanceCursor | None
    ) -> BalancePage: ...
