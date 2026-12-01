from app.main import create_app


def test_openapi_without_database(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)

    app = create_app()

    assert app.state.settings.database_url is None
    assert app.openapi()["openapi"]


def test_factory_reads_environment_settings(monkeypatch):
    monkeypatch.setenv("APP_TITLE", "Test Credits API")

    assert create_app().openapi()["info"]["title"] == "Test Credits API"
