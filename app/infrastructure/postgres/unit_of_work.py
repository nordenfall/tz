from types import TracebackType
from typing import Self

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.application.ports import (
    CreateGenerationUnitOfWork,
    CreditWriter,
    GenerationWriter,
    TopUpUnitOfWork,
)
from app.infrastructure.postgres.credit_writer import SqlAlchemyCreditWriter
from app.infrastructure.postgres.generation_writer import SqlAlchemyGenerationWriter


class SqlAlchemyUnitOfWork(TopUpUnitOfWork, CreateGenerationUnitOfWork):
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._session: AsyncSession | None = None

    @property
    def session(self) -> AsyncSession:
        if self._session is None:
            raise RuntimeError("UnitOfWork must be used inside an async context")
        return self._session

    @property
    def credits(self) -> CreditWriter:
        return SqlAlchemyCreditWriter(self.session)

    @property
    def generations(self) -> GenerationWriter:
        return SqlAlchemyGenerationWriter(self.session)

    async def __aenter__(self) -> Self:
        if self._session is not None:
            raise RuntimeError("UnitOfWork is already active")
        self._session = self._session_factory()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        session = self.session
        try:
            # Closing the session rolls back any transaction still open.
            await session.__aexit__(exc_type, exc_value, traceback)
        finally:
            self._session = None

    async def commit(self) -> None:
        await self.session.commit()

    async def rollback(self) -> None:
        await self.session.rollback()
