from collections.abc import Callable

from app.application.ports import GenerationUnitOfWork
from app.domain.credits import GenerationRefund
from app.domain.generations import Generation, GenerationNotFound


class CompleteGeneration:
    def __init__(self, unit_of_work_factory: Callable[[], GenerationUnitOfWork]) -> None:
        self._unit_of_work_factory = unit_of_work_factory

    async def execute(self, generation_id: int, ok: bool) -> Generation:
        async with self._unit_of_work_factory() as unit_of_work:
            generations = unit_of_work.generations
            generation = await generations.lock(generation_id)
            if generation is None:
                raise GenerationNotFound(f"Generation {generation_id} not found")

            completed, refund_due = generation.complete(ok)
            if completed.status == generation.status:
                return completed

            await generations.save_status(completed)
            if refund_due:
                credits = unit_of_work.credits
                account = await credits.lock_or_create_account(generation.user_id)
                await credits.save_account(account.credit(generation.cost))
                await credits.record_refund(
                    GenerationRefund(
                        user_id=generation.user_id,
                        generation_id=generation.id,
                        amount=generation.cost,
                    )
                )

            await unit_of_work.commit()
            return completed
