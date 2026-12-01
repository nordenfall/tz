from fastapi import FastAPI

from app.config import Settings


def create_app() -> FastAPI:
    settings = Settings()
    app = FastAPI(title=settings.app_title)
    app.state.settings = settings
    return app
