# TASKS — архив

Развёрнутые блоки закрытых эпиков. Ищи нужный эпик по ID.

### B1. Запускаемое приложение и граница транзакции

- [x] B1.1  Зафиксировать границы DDD-модулей, правила сборки приложения и владения транзакцией. Результат — D-001 и D-002 в `DECISIONS.md`. Проверка: `python3 scripts/check_harness_indexes.py`.
- [x] B1.2  Создать Poetry-проект на Python 3.13, настройки и фабрику FastAPI в `app/main.py`. При импорте приложения подключение к БД не требуется. Проверка: `poetry install && poetry run python -c "from app.main import create_app; assert create_app().openapi()['openapi']"`.
- [x] B1.3  Поднять через Compose сервисы `proxy` (Nginx), `api` и `db` (D-006). Только Nginx публикует локальный порт 80. При открытии `http://localhost/` пользователь попадает в Swagger UI. Пути API из ТЗ проходят через прокси в `api:8000` без префикса, PostgreSQL доступен приложению по `db:5432`. Проверка: `docker compose up --build --wait && curl -fsSL http://localhost/ | grep -qi swagger && curl -fsS http://localhost/openapi.json >/dev/null && docker compose exec -T db sh -c 'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"'`.
- [x] B1.4  Реализовать порт UnitOfWork из D-002 и связать его с async_sessionmaker в `create_app()`. В образе для локальной проверки доступны Poetry, pytest и текущие тесты. В `tests/conftest.py` подготовить изолированную тестовую БД либо схему PostgreSQL. Проверить commit и rollback чтением из независимой сессии, после теста удалить только его данные. Проверка: `docker compose up -d --wait db && docker compose run --build --rm -T api poetry run pytest -q tests/integration/test_unit_of_work.py`.

### B2. Пополнение и просмотр счёта

- [x] B2.1  Настроить Alembic и миграцию accounts и credit_operations (D-002–D-005). Проверить точное хранение сотых, запрет отрицательного остатка, глобальную уникальность payment_id и индекс истории. При обычном старте Compose применяет миграции до приёма запросов, повторный запуск сохраняет данные. Проверка: `docker compose run --build --rm -T api poetry run pytest -q tests/integration/test_credit_schema.py`.
- [x] B2.2  Реализовать Account, CreditOperation, порт записи и сценарий TopUp. Новый счёт создаётся при первом пополнении. На доменном уровне проверить арифметику Decimal, в сценарии с подставным репозиторием — новый платёж, точный повтор и конфликт по D-004. Проверка: `docker compose run --build --rm -T api poetry run pytest -q tests/unit/test_topup.py`.
- [x] B2.3  Реализовать PostgreSQL-адаптер пополнения и подключить его к UnitOfWork. Два конкурентных вызова TopUp через отдельные соединения с одним payment_id дают одну запись и одно начисление, включая первое пополнение нового счёта. Проверка: `docker compose run --build --rm -T api poetry run pytest -q tests/integration/test_topup.py`.
- [x] B2.4  Реализовать GetBalance и BalanceReader по D-005. Вернуть остаток и страницу операций одного пользователя в одном снимке, следующую страницу получить по курсору. Проверить пустую историю, изоляцию пользователей и одинаковое время у операций на границе страниц. Проверка: `docker compose run --build --rm -T api poetry run pytest -q tests/integration/test_balance_reader.py`.
- [x] B2.5  Подключить `POST /topup` и `GET /balance?user_id=…` через HTTP-схемы и Depends в `create_app()`. Через HTTP воспроизвести таблицу приёмки B2, проверить 422, оба конфликта 409 и историю после каждого шага. Зафиксировать форматы ответов и курсора в OpenAPI. Проверка: `docker compose run --build --rm -T api poetry run pytest -q tests/unit tests/integration tests/api/test_credits.py`.

### B3. Создание генерации

- [x] B3.1  Добавить ORM-модель и следующую миграцию Alembic для generations, сохранённой стоимости и связи с операциями. На БД с пополнением из B2 проверить обновление схемы, сохранность истории и уникальность пары (generation_id, тип операции). Проверка: `docker compose run --build --rm -T api poetry run pytest -q tests/integration/test_generation_schema.py`.
- [x] B3.2  Реализовать Generation, списание в Account, порт генераций и сценарий CreateGeneration с PostgreSQL-адаптерами по D-001–D-003. Проверить остаток 0.25 после списания с 10.25, отказ при недостатке средств и полный rollback при сбое сохранения генерации. Проверка: `docker compose run --build --rm -T api poetry run pytest -q tests/unit/test_create_generation.py tests/integration/test_create_generation.py`.
- [x] B3.3  Подключить `POST /generations`. Проверить pending и 402 через HTTP. В тесте синхронизировать старт двух запросов на последние 10 кредитов, каждому выделить отдельное соединение PostgreSQL. Проверить ответы, нулевой баланс, одну генерацию и одну операцию списания. Проверка: `docker compose run --build --rm -T api poetry run pytest -q tests/unit tests/integration tests/api`.

### B4. Завершение генерации и возврат

- [x] B4.1  В модели Generation описать переходы pending → done и pending → failed, точный повтор и конфликт результата. Проверить таблицу переходов для обоих значений ok и признак возврата только при первом переходе в failed. Проверка: `docker compose run --build --rm -T api poetry run pytest -q tests/unit/test_complete_generation.py`.
- [x] B4.2  Реализовать CompleteGeneration в одной транзакции с блокировкой генерации. Проверить возврат сохранённой стоимости, откат при сбое и два пересекающихся complete(false) через независимые соединения PostgreSQL. Убедиться, что в истории один возврат и итоговый остаток восстановлен ровно один раз. Проверка: `docker compose run --build --rm -T api poetry run pytest -q tests/integration/test_complete_generation.py`.
- [x] B4.3  Подключить `POST /generations/{id}/complete`. По HTTP проверить done, failed, повторы обоих исходов, 409 при смене исхода и 404 для неизвестного id. Проверить итог через GET /balance. Проверка: `docker compose run --build --rm -T api poetry run pytest -q tests/unit tests/integration tests/api`.
