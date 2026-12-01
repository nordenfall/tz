from contextlib import asynccontextmanager
from functools import partial

from fastapi import FastAPI
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import Settings
from app.infrastructure.postgres.unit_of_work import SqlAlchemyUnitOfWork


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
    if engine is not None:
        session_factory = async_sessionmaker(engine, expire_on_commit=False)
        app.state.session_factory = session_factory
        app.state.unit_of_work_factory = partial(SqlAlchemyUnitOfWork, session_factory)
    return app
