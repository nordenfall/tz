from decimal import Decimal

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
