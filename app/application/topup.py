from collections.abc import Callable
from decimal import Decimal

from app.application.ports import TopUpUnitOfWork
from app.domain.credits import CreditOperation


class PaymentConflict(Exception):
    def __init__(self, payment_id: str) -> None:
        self.payment_id = payment_id
        super().__init__(f"Payment {payment_id!r} has already been used with different details")


class TopUp:
    def __init__(self, unit_of_work_factory: Callable[[], TopUpUnitOfWork]) -> None:
        self._unit_of_work_factory = unit_of_work_factory

    async def execute(self, user_id: str, payment_id: str, amount: Decimal) -> CreditOperation:
        operation = CreditOperation(user_id=user_id, payment_id=payment_id, amount=amount)
        async with self._unit_of_work_factory() as unit_of_work:
            credits = unit_of_work.credits
            existing = await credits.find_topup(payment_id)
            if existing is None:
                account = await credits.lock_or_create_account(user_id)
                existing = await credits.record_topup(operation)
                if existing is None:
                    await credits.save_account(account.credit(operation.amount))
                    await unit_of_work.commit()
                    return operation

            if existing.user_id != operation.user_id or existing.amount != operation.amount:
                raise PaymentConflict(payment_id)
            return existing
