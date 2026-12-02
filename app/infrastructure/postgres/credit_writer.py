from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.ports import CreditWriter
from app.domain.credits import Account, CreditOperation, GenerationDebit, GenerationRefund
from app.infrastructure.postgres.credit_tables import accounts, credit_operations


class SqlAlchemyCreditWriter(CreditWriter):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_topup(self, payment_id: str) -> CreditOperation | None:
        operations = credit_operations.c
        result = await self._session.execute(
            select(
                operations.user_id, operations.payment_id, operations.amount, operations.type
            ).where(operations.payment_id == payment_id)
        )
        row = result.mappings().one_or_none()
        return CreditOperation.model_validate(row) if row is not None else None

    async def lock_or_create_account(self, user_id: str) -> Account:
        await self._session.execute(
            insert(accounts)
            .values(user_id=user_id)
            .on_conflict_do_nothing(index_elements=[accounts.c.user_id])
        )
        result = await self._session.execute(
            select(accounts).where(accounts.c.user_id == user_id).with_for_update()
        )
        return Account.model_validate(result.mappings().one())

    async def record_topup(self, operation: CreditOperation) -> CreditOperation | None:
        inserted = await self._session.scalar(
            insert(credit_operations)
            .values(**operation.model_dump())
            .on_conflict_do_nothing(index_elements=[credit_operations.c.payment_id])
            .returning(credit_operations.c.payment_id)
        )
        if inserted is not None:
            return None

        # A new statement at READ COMMITTED can see the transaction that won the insert.
        existing = await self.find_topup(operation.payment_id)
        if existing is None:
            raise RuntimeError("Conflicting payment disappeared before it could be read")
        return existing

    async def save_account(self, account: Account) -> None:
        await self._session.execute(
            update(accounts)
            .where(accounts.c.user_id == account.user_id)
            .values(balance=account.balance)
        )

    async def record_debit(self, operation: GenerationDebit) -> None:
        await self._session.execute(
            insert(credit_operations).values(
                user_id=operation.user_id,
                generation_id=operation.generation_id,
                type="debit",
                amount=operation.amount.copy_negate(),
            )
        )

    async def record_refund(self, operation: GenerationRefund) -> None:
        await self._session.execute(
            insert(credit_operations).values(type="refund", **operation.model_dump())
        )
