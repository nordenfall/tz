# PROGRESS — архив

Секции закрытых эпиков и полные разборы граблей. Ищи нужный эпик по ID,
разбор — по дате из индекса прогресса.

---

## Грабли — полные разборы

2026-12-02  Linux-песочница Codex и автономный прогон

На хосте со включённым `kernel.apparmor_restrict_unprivileged_userns` команды
в песочнице Codex CLI 0.172.0 завершались с ошибками `bwrap` при настройке
loopback или `uid_map`. Codex вернул `blocked`, а `run_plan.py` сохранил статус
B1.2 и причину в `.git/plan-run/B1.2/last-failure`. Встроенный режим Landlock
этой версии потребовал bubblewrap для изоляции сокетов app-server.

Для возобновления запуск Codex перенесён в одноразовые контейнеры
`tz-plan-worker:local` через `.git/plan-run/container-bin/codex`. Контейнер
работает без дополнительных capabilities и сокета Docker. Репозиторий
доступен на запись, файлы CLI и авторизации подключены только на чтение,
остальной файловый раздел контейнера — только на чтение с временными рабочими
каталогами. Команды приёмки по-прежнему выполняет `run_plan.py` на хосте.
Глобальные настройки AppArmor сохранены. Poetry установлена в отдельное
окружение `.git/plan-run/poetry-venv` для проверок на хосте.

Перед запуском Compose порт 80 занимал системный Apache. Пользователь
освободил порт, это подтверждено командой `ss -ltn '( sport = :80 )'`.

## B1

2026-12-02  B1.1 завершена. Границы DDD и Clean Architecture, внедрение зависимостей и транзакции PostgreSQL записаны в D-001 и D-002 файла `DECISIONS.md`. Проверка: `python3 scripts/check_harness_indexes.py` (код 0).
2026-12-02  B1.2 заблокирована. B1.2 не выполнена. Песочница завершается с ошибкой `bwrap: loopback: Failed RTM_NEWADDR: Operation not permitted` при чтении проектных файлов, а `apply_patch` не смог записать `pyproject.toml` и `app/__init__.py`. Артефакты и тесты не созданы. Для продолжения нужен рабочий доступ к чтению и записи в каталоге проекта. Журнал: /home/norden/Documents/tz/.git/plan-run/B1.2/last-failure
2026-12-02  B1.2 B1.2 выполнена. Созданы `pyproject.toml`, `poetry.lock`, `app/__init__.py`, `app/config.py`, `app/main.py` и `tests/unit/test_app_factory.py`. Фабрика FastAPI строит OpenAPI без подключения к БД. Команда приёмки, `poetry check --lock` и оба теста прошли на Python 3.13 в локальной `.venv`. Проверка: `poetry install && poetry run python -c "from app.main import create_app; assert create_app().openapi()['openapi']"` (код 0).
2026-12-02  B1.3 B1.3 выполнена. Только Nginx публикует 127.0.0.1:80. Корень ведёт в Swagger UI, пути передаются в api:8000 без префикса, API настроен на db:5432. Файлы `compose.yaml`, `Dockerfile`, `.dockerignore`, `nginx/default.conf`, `tests/acceptance/test_proxy.py`. `compose config` и 4 теста прошли с локальным Nginx. Передача всех четырёх путей ТЗ проверена на временном обработчике. Полную проверку Compose запустит скрипт на хосте, поскольку здесь Docker недоступен. Проверка: `docker compose up --build --wait && curl -fsSL http://localhost/ | grep -qi swagger && curl -fsS http://localhost/openapi.json >/dev/null && docker compose exec -T db sh -c 'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"'` (код 0).
2026-12-02  B1.4 B1.4 выполнена. Порт UnitOfWork и PostgreSQL-адаптер подключены к async_sessionmaker в create_app(). На PostgreSQL 17 прошли 4 интеграционных и 2 модульных теста. Commit и rollback проверены чтением из независимой сессии, удаление всех тестовых схем подтверждено. Команду Compose запустит внешний скрипт на хосте. Код: `app/application/ports.py`, `app/infrastructure/postgres/unit_of_work.py`, `app/main.py`. Тесты: `tests/conftest.py`, `tests/integration/test_unit_of_work.py`. Проверка: `docker compose up -d --wait db && docker compose run --build --rm -T api poetry run pytest -q tests/integration/test_unit_of_work.py` (код 0).
