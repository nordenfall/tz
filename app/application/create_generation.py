from collections.abc import Callable
from decimal import Decimal

from app.application.ports import CreateGenerationUnitOfWork
from app.domain.credits import GenerationDebit
from app.domain.generations import Generation

GENERATION_COST = Decimal("10.00")


class CreateGeneration:
    def __init__(self, unit_of_work_factory: Callable[[], CreateGenerationUnitOfWork]) -> None:
        self._unit_of_work_factory = unit_of_work_factory

    async def execute(self, user_id: str) -> Generation:
        async with self._unit_of_work_factory() as unit_of_work:
            credits = unit_of_work.credits
            account = await credits.lock_or_create_account(user_id)
            await credits.save_account(account.debit(GENERATION_COST))
            generation = await unit_of_work.generations.add_pending(user_id, GENERATION_COST)
            await credits.record_debit(
                GenerationDebit(
                    user_id=user_id, generation_id=generation.id, amount=generation.cost
                )
            )
            await unit_of_work.commit()
            return generation
