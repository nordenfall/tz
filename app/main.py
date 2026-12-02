from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import partial

from fastapi import FastAPI, HTTPException
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.application.complete_generation import CompleteGeneration
from app.application.create_generation import CreateGeneration
from app.application.get_balance import GetBalance
from app.application.topup import TopUp
from app.config import Settings
from app.infrastructure.postgres.balance_reader import SqlAlchemyBalanceReader
from app.infrastructure.postgres.unit_of_work import SqlAlchemyUnitOfWork
from app.presentation.http.credits import create_credits_router
from app.presentation.http.generations import create_generations_router


def create_app() -> FastAPI:
    settings = Settings()
    engine = create_async_engine(settings.database_url) if settings.database_url else None

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        try:
            yield
        finally:
            if engine is not None:
                await engine.dispose()

    app = FastAPI(title=settings.app_title, lifespan=lifespan)
    app.state.settings = settings
    session_factory = (
        async_sessionmaker(engine, expire_on_commit=False) if engine is not None else None
    )
    unit_of_work_factory = None
    if session_factory is not None:
        unit_of_work_factory = partial(SqlAlchemyUnitOfWork, session_factory)
        app.state.session_factory = session_factory
        app.state.unit_of_work_factory = unit_of_work_factory

    def provide_topup() -> TopUp:
        if unit_of_work_factory is None:
            raise HTTPException(status_code=503, detail="Database is not configured")
        return TopUp(unit_of_work_factory)

    def provide_create_generation() -> CreateGeneration:
        if unit_of_work_factory is None:
            raise HTTPException(status_code=503, detail="Database is not configured")
        return CreateGeneration(unit_of_work_factory)

    def provide_complete_generation() -> CompleteGeneration:
        if unit_of_work_factory is None:
            raise HTTPException(status_code=503, detail="Database is not configured")
        return CompleteGeneration(unit_of_work_factory)

    async def provide_balance() -> AsyncIterator[GetBalance]:
        if session_factory is None:
            raise HTTPException(status_code=503, detail="Database is not configured")
        async with session_factory() as session:
            yield GetBalance(SqlAlchemyBalanceReader(session))

    app.include_router(create_credits_router(provide_topup, provide_balance))
    app.include_router(
        create_generations_router(provide_create_generation, provide_complete_generation)
    )
    return app
