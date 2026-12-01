from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_title: str = "Credits and Generations"
    database_url: str | None = None
