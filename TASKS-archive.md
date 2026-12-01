# TASKS — архив

Развёрнутые блоки закрытых эпиков. Ищи нужный эпик по ID.

### B1. Запускаемое приложение и граница транзакции

- [x] B1.1  Зафиксировать границы DDD-модулей, правила сборки приложения и владения транзакцией. Результат — D-001 и D-002 в `DECISIONS.md`. Проверка: `python3 scripts/check_harness_indexes.py`.
- [x] B1.2  Создать Poetry-проект на Python 3.13, настройки и фабрику FastAPI в `app/main.py`. При импорте приложения подключение к БД не требуется. Проверка: `poetry install && poetry run python -c "from app.main import create_app; assert create_app().openapi()['openapi']"`.
- [x] B1.3  Поднять через Compose сервисы `proxy` (Nginx), `api` и `db` (D-006). Только Nginx публикует локальный порт 80. При открытии `http://localhost/` пользователь попадает в Swagger UI. Пути API из ТЗ проходят через прокси в `api:8000` без префикса, PostgreSQL доступен приложению по `db:5432`. Проверка: `docker compose up --build --wait && curl -fsSL http://localhost/ | grep -qi swagger && curl -fsS http://localhost/openapi.json >/dev/null && docker compose exec -T db sh -c 'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"'`.
- [x] B1.4  Реализовать порт UnitOfWork из D-002 и связать его с async_sessionmaker в `create_app()`. В образе для локальной проверки доступны Poetry, pytest и текущие тесты. В `tests/conftest.py` подготовить изолированную тестовую БД либо схему PostgreSQL. Проверить commit и rollback чтением из независимой сессии, после теста удалить только его данные. Проверка: `docker compose up -d --wait db && docker compose run --build --rm -T api poetry run pytest -q tests/integration/test_unit_of_work.py`.
