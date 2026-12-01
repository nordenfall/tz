# PROGRESS

Append-only лог фактов. Только то, что **стало правдой**: что сделано, где лежит,
что проверено. Не рассуждения, не планы — планы в `TASKS.md`.

Формат: `YYYY-MM-DD  факт. Файлы/пути.`

Правила:
- Только дописывать **в конец своей секции**. Никогда не переписывать и не
  удалять строки.
- Одна строка = один факт. Всегда указывать конкретные пути к файлам.
- Записывать сразу после завершения подтаски, не в конце сессии.
- Провалы и откаты фиксировать тоже — они экономят время в будущем.

## Секции

Одна секция = один эпик, плюс две сквозные. Взял новый эпик — завёл секцию,
порядок секций совпадает с порядком работы.

| Секция | Что туда |
|---|---|
| `## Процесс` | state-файлы, промпты агентов, решения без привязки к эпику |
| `## <ID эпика>` | всё по этому эпику |
| `## Доработки` | правки по эпикам, уже уехавшим в архив. Сквозная |
| `## Грабли` | что не сработало и почему. Сквозная; здесь индекс, разборы в архиве |

При продолжении ищи факты по текущей подзадаче в секции её эпика.
В `## Грабли` ищи совпадение по симптому.

## Архивация

При закрытии эпика оставь его секцию как секцию предыдущего эпика. Более
ранние закрытые секции целиком перенеси в `PROGRESS-archive.md`.

Что не архивируется: `## Грабли`, `## Доработки`, секция активного эпика,
секция предыдущего.

`## Грабли` живёт в двух частях: здесь строка «дата · урок · признак» на
каждую граблю, полный разбор — в `PROGRESS-archive.md`, секция
`## Грабли — полные разборы`. Пишутся обе части одним движением. Совпал
признак — иди за полным разбором по дате.

Строка из закрытого эпика объясняет решение — она переезжает в `DECISIONS.md`
строкой «Почему», а в архив уходит как обычно.

Строки не удалять никогда, только переносить.

---

## Процесс

2026-12-02  В Backlog файла `TASKS.md` записаны эпики B1–B5 с критериями по пунктам 1–5 `docs/spec.md`. В Active развёрнут B1.
2026-12-02  По ответу пользователя закрыт Q1. Точность до сотой кредита зафиксирована в D-003 в `DECISIONS.md` и в критериях B2 в `TASKS.md`.
2026-12-02  Закрыт Q2. Успешный точный повтор payment_id и ответ 409 при изменении суммы или пользователя закреплены в D-004 в `DECISIONS.md` и критериях B2 в `TASKS.md`.
2026-12-02  В `TASKS.md` добавлены примеры B2 для повторной доставки, конфликта и самостоятельного платежа, уточнены критерии конкурентных сценариев B3–B4 и README в B5. В `DECISIONS.md` уточнены границы портов и ответственность за payment_id, добавлено D-005 с условным профилем чтений и записей. Проверка индексов: `python3 scripts/check_harness_indexes.py`.
2026-12-02  Локальный вход через Nginx записан в D-006 в `DECISIONS.md`, критерии B1.3 и B5 обновлены в `TASKS.md`.
2026-12-02  В `TASKS.md` подготовлены все пять эпиков для последовательного прогона, включая возобновление, приёмку через Nginx и запуск на чистой БД. Сверены 17 уникальных ID и 17 команд проверки (`bash -n`), первая открытая строка — B1.2. Проверка индексов: `python3 scripts/check_harness_indexes.py`.
2026-12-02  Добавлен исполнитель `scripts/run_plan.py`. Команда `python3 scripts/run_plan.py --dry-run` выбирает B1.2. В отдельном временном Git-репозитории с подставным Codex и тестовыми командами проверены прохождение B1–B5, архивы, ошибка проверки, повторная попытка, блокировка, продолжение и защита от второго процесса.

---

## B1

2026-12-02  B1.1 завершена. Границы DDD и Clean Architecture, внедрение зависимостей и транзакции PostgreSQL записаны в D-001 и D-002 файла `DECISIONS.md`. Проверка: `python3 scripts/check_harness_indexes.py` (код 0).
2026-12-02  B1.2 заблокирована. B1.2 не выполнена. Песочница завершается с ошибкой `bwrap: loopback: Failed RTM_NEWADDR: Operation not permitted` при чтении проектных файлов, а `apply_patch` не смог записать `pyproject.toml` и `app/__init__.py`. Артефакты и тесты не созданы. Для продолжения нужен рабочий доступ к чтению и записи в каталоге проекта. Журнал: /home/norden/Documents/tz/.git/plan-run/B1.2/last-failure
2026-12-02  B1.2 B1.2 выполнена. Созданы `pyproject.toml`, `poetry.lock`, `app/__init__.py`, `app/config.py`, `app/main.py` и `tests/unit/test_app_factory.py`. Фабрика FastAPI строит OpenAPI без подключения к БД. Команда приёмки, `poetry check --lock` и оба теста прошли на Python 3.13 в локальной `.venv`. Проверка: `poetry install && poetry run python -c "from app.main import create_app; assert create_app().openapi()['openapi']"` (код 0).
2026-12-02  B1.3 B1.3 выполнена. Только Nginx публикует 127.0.0.1:80. Корень ведёт в Swagger UI, пути передаются в api:8000 без префикса, API настроен на db:5432. Файлы `compose.yaml`, `Dockerfile`, `.dockerignore`, `nginx/default.conf`, `tests/acceptance/test_proxy.py`. `compose config` и 4 теста прошли с локальным Nginx. Передача всех четырёх путей ТЗ проверена на временном обработчике. Полную проверку Compose запустит скрипт на хосте, поскольку здесь Docker недоступен. Проверка: `docker compose up --build --wait && curl -fsSL http://localhost/ | grep -qi swagger && curl -fsS http://localhost/openapi.json >/dev/null && docker compose exec -T db sh -c 'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"'` (код 0).
2026-12-02  B1.4 B1.4 выполнена. Порт UnitOfWork и PostgreSQL-адаптер подключены к async_sessionmaker в create_app(). На PostgreSQL 17 прошли 4 интеграционных и 2 модульных теста. Commit и rollback проверены чтением из независимой сессии, удаление всех тестовых схем подтверждено. Команду Compose запустит внешний скрипт на хосте. Код: `app/application/ports.py`, `app/infrastructure/postgres/unit_of_work.py`, `app/main.py`. Тесты: `tests/conftest.py`, `tests/integration/test_unit_of_work.py`. Проверка: `docker compose up -d --wait db && docker compose run --build --rm -T api poetry run pytest -q tests/integration/test_unit_of_work.py` (код 0).

---

## B2

2026-12-02  B2.1 B2.1 выполнена. Alembic создаёт `accounts` и `credit_operations`. Интеграционные тесты подтвердили точное хранение сотых, запрет отрицательного остатка, глобальную уникальность `payment_id` и порядок индекса истории. На PostgreSQL 17 прошли 10 тестов. При двух локальных запусках команды API из Compose миграция завершалась до первого успешного HTTP-запроса, а данные сохранились. Итоговую проверку Docker Compose запустит внешний скрипт. Файлы: `alembic.ini`, `migrations/`, `compose.yaml`, `tests/integration/test_credit_schema.py`. Проверка: `docker compose up -d --wait db && docker compose run --build --rm -T api poetry run pytest -q tests/integration/test_credit_schema.py` (код 0).
2026-12-02  B2.2 B2.2 выполнена. TopUp создаёт счёт при первом пополнении, принимает численно равный повтор без повторного начисления и сообщает о конфликте при смене суммы или пользователя по D-004. Локально прошли все 12 модульных тестов, включая 10 тестов B2.2. Проверку Docker Compose запустит внешний скрипт. Файлы — `app/domain/credits.py`, `app/application/ports.py`, `app/application/topup.py`, `tests/unit/test_topup.py`. Проверка: `docker compose up -d --wait db && docker compose run --build --rm -T api poetry run pytest -q tests/unit/test_topup.py` (код 0).
2026-12-02  B2.3 B2.3 выполнена. Два конкурентных вызова TopUp с одним payment_id через отдельные соединения дают одну запись и одно начисление для нового и существующего счёта. Конфликт по сумме или пользователю откатывается. На PostgreSQL в изолированных схемах прошли 4 теста B2.3 и все 24 модульных и интеграционных теста. Проверку Docker Compose запустит внешний скрипт. Код и тесты — `app/infrastructure/postgres/credit_writer.py`, `app/infrastructure/postgres/unit_of_work.py`, `tests/integration/test_topup.py`, `tests/integration/__init__.py`. Последний файл позволяет pytest собрать одноимённые модульные и интеграционные тесты вместе. Проверка: `docker compose up -d --wait db && docker compose run --build --rm -T api poetry run pytest -q tests/integration/test_topup.py` (код 0).
2026-12-02  B2.4 B2.4 выполнена. GetBalance возвращает остаток и историю из одного снимка PostgreSQL одним запросом. Курсор `(created_at, id)` сохраняет порядок при одинаковом времени операций. По умолчанию страница содержит до 50 операций, допустимый размер — от 1 до 100. В изолированных схемах PostgreSQL прошли все 28 модульных и интеграционных тестов, включая 4 проверки B2.4. Итоговый запуск Docker Compose выполнит внешний скрипт. [GetBalance](/home/norden/Documents/tz/app/application/get_balance.py) · [Порт BalanceReader](/home/norden/Documents/tz/app/application/ports.py) · [PostgreSQL-адаптер](/home/norden/Documents/tz/app/infrastructure/postgres/balance_reader.py) · [Интеграционные тесты](/home/norden/Documents/tz/tests/integration/test_balance_reader.py) Проверка: `docker compose up -d --wait db && docker compose run --build --rm -T api poetry run pytest -q tests/integration/test_balance_reader.py` (код 0).

---

## Доработки

---

## Грабли

Строка на каждую граблю: `YYYY-MM-DD  урок · признак`. Полный разбор — в
`PROGRESS-archive.md`, секция `## Грабли — полные разборы`.

2026-12-02  Локальный Codex остановился из-за запрета пользовательских пространств имён · B1.2 получила `[!]` после ошибки `bwrap: loopback: Failed RTM_NEWADDR: Operation not permitted`.
