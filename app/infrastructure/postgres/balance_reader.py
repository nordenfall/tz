from decimal import Decimal

from sqlalchemy import select, true, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.ports import BalanceCursor, BalanceOperation, BalancePage, BalanceReader
from app.infrastructure.postgres.credit_tables import accounts, credit_operations


class SqlAlchemyBalanceReader(BalanceReader):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def read(
        self, user_id: str, *, limit: int, cursor: BalanceCursor | None
    ) -> BalancePage:
        operations = credit_operations.c
        history = (
            select(
                operations.id,
                operations.created_at,
                operations.type,
                operations.amount,
                operations.payment_id,
            )
            .where(operations.user_id == accounts.c.user_id)
            .correlate(accounts)
        )
        if cursor is not None:
            history = history.where(
                tuple_(operations.created_at, operations.id) < (cursor.created_at, cursor.id)
            )
        page = (
            history.order_by(operations.created_at.desc(), operations.id.desc())
            .limit(limit + 1)
            .lateral()
        )

        statement = (
            select(accounts.c.balance, page)
            .select_from(accounts.outerjoin(page, true()))
            .where(accounts.c.user_id == user_id)
            .order_by(page.c.created_at.desc(), page.c.id.desc())
        )
        rows = (await self._session.execute(statement)).all()
        if not rows:
            return BalancePage(balance=Decimal("0.00"), operations=(), next_cursor=None)

        items = tuple(
            BalanceOperation(row.id, row.created_at, row.type, row.amount, row.payment_id)
            for row in rows[:limit]
            if row.id is not None
        )
        next_cursor = None
        if len(rows) > limit:
            last = items[-1]
            next_cursor = BalanceCursor(last.created_at, last.id)
        return BalancePage(balance=rows[0].balance, operations=items, next_cursor=next_cursor)
