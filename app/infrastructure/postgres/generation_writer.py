from decimal import Decimal

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.ports import GenerationWriter
from app.domain.generations import Generation
from app.infrastructure.postgres.credit_tables import GenerationRow


class SqlAlchemyGenerationWriter(GenerationWriter):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add_pending(self, user_id: str, cost: Decimal) -> Generation:
        row = GenerationRow(user_id=user_id, cost=cost, status="pending")
        self._session.add(row)
        await self._session.flush()
        return Generation.model_validate(row, from_attributes=True)

    async def lock(self, generation_id: int) -> Generation | None:
        row = await self._session.scalar(
            select(GenerationRow).where(GenerationRow.id == generation_id).with_for_update()
        )
        return Generation.model_validate(row, from_attributes=True) if row is not None else None

    async def save_status(self, generation: Generation) -> None:
        await self._session.execute(
            update(GenerationRow)
            .where(GenerationRow.id == generation.id)
            .values(status=generation.status)
        )
