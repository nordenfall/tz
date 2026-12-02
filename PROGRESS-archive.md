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

Локальная служба `tz-plan.service` запускала `scripts/run_plan.py --once` для
каждой подтаски, затем создавала коммит и отправляла его в `origin/main`.
Общий журнал находится в `.git/plan-run/supervisor.log`.

2026-12-02  Виртуальные окружения Poetry на хосте и в Docker

Контейнер B1.3 создал `.venv` в общем репозитории. Путь к Python 3.13 внутри
контейнера отличался от пути на хосте. Хостовая обёртка
`.git/plan-run/container-bin/poetry` задаёт `POETRY_VIRTUALENVS_IN_PROJECT=false`.
В следующих подсессиях `.venv` размещалась в отдельном `tmpfs`. Созданное
ранее окружение сохранено в `.git/plan-run/worker-project-venv`. Приёмка на
хосте прошла с отдельным окружением Poetry.

2026-12-02  Возврат при предельной сумме пополнения

HTTP-сценарий пополнил счёт на 10.00, списал их за генерацию и пополнил счёт
на 9999999999999999.99. При `complete(false)` проверка модели Account
отклоняла ожидаемый результат 10000000000000009.99. Ошибка воспроизводится в
`.git/plan-run/balance-capacity-repro.log`. Миграция `0003_account_balance_precision`
и D-007 расширили накопленный остаток до 38 разрядов. Сценарий добавлен в
`tests/api/test_generations.py` и прошёл при чистой приёмке.

## B1

2026-12-02  B1.1 завершена. Границы DDD и Clean Architecture, внедрение зависимостей и транзакции PostgreSQL записаны в D-001 и D-002 файла `DECISIONS.md`. Проверка: `python3 scripts/check_harness_indexes.py` (код 0).
2026-12-02  B1.2 заблокирована. B1.2 не выполнена. Песочница завершается с ошибкой `bwrap: loopback: Failed RTM_NEWADDR: Operation not permitted` при чтении проектных файлов, а `apply_patch` не смог записать `pyproject.toml` и `app/__init__.py`. Артефакты и тесты не созданы. Для продолжения нужен рабочий доступ к чтению и записи в каталоге проекта. Журнал: /home/norden/Documents/tz/.git/plan-run/B1.2/last-failure
2026-12-02  B1.2 B1.2 выполнена. Созданы `pyproject.toml`, `poetry.lock`, `app/__init__.py`, `app/config.py`, `app/main.py` и `tests/unit/test_app_factory.py`. Фабрика FastAPI строит OpenAPI без подключения к БД. Команда приёмки, `poetry check --lock` и оба теста прошли на Python 3.13 в локальной `.venv`. Проверка: `poetry install && poetry run python -c "from app.main import create_app; assert create_app().openapi()['openapi']"` (код 0).
2026-12-02  B1.3 B1.3 выполнена. Только Nginx публикует 127.0.0.1:80. Корень ведёт в Swagger UI, пути передаются в api:8000 без префикса, API настроен на db:5432. Файлы `compose.yaml`, `Dockerfile`, `.dockerignore`, `nginx/default.conf`, `tests/acceptance/test_proxy.py`. `compose config` и 4 теста прошли с локальным Nginx. Передача всех четырёх путей ТЗ проверена на временном обработчике. Полную проверку Compose запустит скрипт на хосте, поскольку здесь Docker недоступен. Проверка: `docker compose up --build --wait && curl -fsSL http://localhost/ | grep -qi swagger && curl -fsS http://localhost/openapi.json >/dev/null && docker compose exec -T db sh -c 'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"'` (код 0).
2026-12-02  B1.4 B1.4 выполнена. Порт UnitOfWork и PostgreSQL-адаптер подключены к async_sessionmaker в create_app(). На PostgreSQL 17 прошли 4 интеграционных и 2 модульных теста. Commit и rollback проверены чтением из независимой сессии, удаление всех тестовых схем подтверждено. Команду Compose запустит внешний скрипт на хосте. Код: `app/application/ports.py`, `app/infrastructure/postgres/unit_of_work.py`, `app/main.py`. Тесты: `tests/conftest.py`, `tests/integration/test_unit_of_work.py`. Проверка: `docker compose up -d --wait db && docker compose run --build --rm -T api poetry run pytest -q tests/integration/test_unit_of_work.py` (код 0).

## B2

2026-12-02  B2.1 B2.1 выполнена. Alembic создаёт `accounts` и `credit_operations`. Интеграционные тесты подтвердили точное хранение сотых, запрет отрицательного остатка, глобальную уникальность `payment_id` и порядок индекса истории. На PostgreSQL 17 прошли 10 тестов. При двух локальных запусках команды API из Compose миграция завершалась до первого успешного HTTP-запроса, а данные сохранились. Итоговую проверку Docker Compose запустит внешний скрипт. Файлы: `alembic.ini`, `migrations/`, `compose.yaml`, `tests/integration/test_credit_schema.py`. Проверка: `docker compose up -d --wait db && docker compose run --build --rm -T api poetry run pytest -q tests/integration/test_credit_schema.py` (код 0).
2026-12-02  B2.2 B2.2 выполнена. TopUp создаёт счёт при первом пополнении, принимает численно равный повтор без повторного начисления и сообщает о конфликте при смене суммы или пользователя по D-004. Локально прошли все 12 модульных тестов, включая 10 тестов B2.2. Проверку Docker Compose запустит внешний скрипт. Файлы — `app/domain/credits.py`, `app/application/ports.py`, `app/application/topup.py`, `tests/unit/test_topup.py`. Проверка: `docker compose up -d --wait db && docker compose run --build --rm -T api poetry run pytest -q tests/unit/test_topup.py` (код 0).
2026-12-02  B2.3 B2.3 выполнена. Два конкурентных вызова TopUp с одним payment_id через отдельные соединения дают одну запись и одно начисление для нового и существующего счёта. Конфликт по сумме или пользователю откатывается. На PostgreSQL в изолированных схемах прошли 4 теста B2.3 и все 24 модульных и интеграционных теста. Проверку Docker Compose запустит внешний скрипт. Код и тесты — `app/infrastructure/postgres/credit_writer.py`, `app/infrastructure/postgres/unit_of_work.py`, `tests/integration/test_topup.py`, `tests/integration/__init__.py`. Последний файл позволяет pytest собрать одноимённые модульные и интеграционные тесты вместе. Проверка: `docker compose up -d --wait db && docker compose run --build --rm -T api poetry run pytest -q tests/integration/test_topup.py` (код 0).
2026-12-02  B2.4 B2.4 выполнена. GetBalance возвращает остаток и историю из одного снимка PostgreSQL одним запросом. Курсор `(created_at, id)` сохраняет порядок при одинаковом времени операций. По умолчанию страница содержит до 50 операций, допустимый размер — от 1 до 100. В изолированных схемах PostgreSQL прошли все 28 модульных и интеграционных тестов, включая 4 проверки B2.4. Итоговый запуск Docker Compose выполнит внешний скрипт. [GetBalance](/home/norden/Documents/tz/app/application/get_balance.py) · [Порт BalanceReader](/home/norden/Documents/tz/app/application/ports.py) · [PostgreSQL-адаптер](/home/norden/Documents/tz/app/infrastructure/postgres/balance_reader.py) · [Интеграционные тесты](/home/norden/Documents/tz/tests/integration/test_balance_reader.py) Проверка: `docker compose up -d --wait db && docker compose run --build --rm -T api poetry run pytest -q tests/integration/test_balance_reader.py` (код 0).
2026-12-02  B2.5 B2.5 выполнен. `POST /topup` и `GET /balance` подключены через `Depends` в [app/main.py](/home/norden/Documents/tz/app/main.py). OpenAPI описывает ответы, суммы строками с двумя десятичными знаками и пару `cursor_created_at` / `cursor_id` для следующей страницы. [HTTP-схемы](/home/norden/Documents/tz/app/presentation/http/credit_schemas.py) [HTTP-тесты](/home/norden/Documents/tz/tests/api/test_credits.py) покрывают таблицу B2, историю после каждого шага, 422, оба конфликта 409, параллельный повтор и пагинацию при одинаковом времени операций. В изолированных схемах PostgreSQL прошли все 43 теста. Проверку Docker Compose запустит внешний скрипт. Проверка: `docker compose up -d --wait db && docker compose run --build --rm -T api poetry run pytest -q tests/unit tests/integration tests/api/test_credits.py` (код 0).

## B3

2026-12-02  B3.1 B3.1 выполнена. Добавлена ORM-модель `GenerationRow` со стоимостью `NUMERIC(18, 2)`. Миграция `0002_generation_schema` связывает операции с генерациями и обеспечивает уникальность пары `(generation_id, type)`. На изолированных схемах PostgreSQL прошли 4 целевых теста и все 47 тестов unit, integration и API. Подтверждены сохранность баланса и истории B2, точность стоимости и ограничения связи. Итоговый запуск Docker Compose выполнит внешний скрипт. [ORM-модель](/home/norden/Documents/tz/app/infrastructure/postgres/credit_tables.py) · [Миграция](/home/norden/Documents/tz/migrations/versions/0002_generation_schema.py) · [Тесты](/home/norden/Documents/tz/tests/integration/test_generation_schema.py) Проверка: `docker compose up -d --wait db && docker compose run --build --rm -T api poetry run pytest -q tests/integration/test_generation_schema.py` (код 0).
2026-12-02  B3.2 B3.2 выполнена. CreateGeneration блокирует счёт и в одной транзакции списывает 10.00, сохраняет генерацию в статусе pending и записывает списание в историю. На изолированных схемах PostgreSQL подтверждены остаток 0.25 из 10.25, отказ при нехватке средств и полный откат при сбое сохранения. Прошли 7 целевых и 54 теста в общем прогоне. Итоговый запуск Docker Compose выполнит внешний скрипт. [CreateGeneration](/home/norden/Documents/tz/app/application/create_generation.py) · [Generation](/home/norden/Documents/tz/app/domain/generations.py) · [Account](/home/norden/Documents/tz/app/domain/credits.py) · [Порты](/home/norden/Documents/tz/app/application/ports.py) · [Адаптеры PostgreSQL](/home/norden/Documents/tz/app/infrastructure/postgres) · [Юнит-тесты](/home/norden/Documents/tz/tests/unit/test_create_generation.py) · [Интеграционные тесты](/home/norden/Documents/tz/tests/integration/test_create_generation.py) Проверка: `docker compose up -d --wait db && docker compose run --build --rm -T api poetry run pytest -q tests/unit/test_create_generation.py tests/integration/test_create_generation.py` (код 0).
2026-12-02  B3.3 B3.3 выполнен. `POST /generations` возвращает `201 Created` с `id`, `user_id`, `cost` и статусом `pending`, а при нехватке кредитов — `402`. [Маршрут](/home/norden/Documents/tz/app/presentation/http/generations.py) Два синхронизированных HTTP-запроса на последние 10 кредитов использовали разные соединения PostgreSQL и получили `201` и `402`. В базе подтверждены нулевой баланс, одна генерация и одно списание. [Тесты](/home/norden/Documents/tz/tests/api/test_generations.py) На изолированных схемах PostgreSQL прошли все 56 тестов unit, integration и API. Итоговый запуск Docker Compose выполнит внешний скрипт. Проверка: `docker compose up -d --wait db && docker compose run --build --rm -T api poetry run pytest -q tests/unit tests/integration tests/api` (код 0).
