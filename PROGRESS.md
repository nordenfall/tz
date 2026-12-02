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

## B3

2026-12-02  B3.1 B3.1 выполнена. Добавлена ORM-модель `GenerationRow` со стоимостью `NUMERIC(18, 2)`. Миграция `0002_generation_schema` связывает операции с генерациями и обеспечивает уникальность пары `(generation_id, type)`. На изолированных схемах PostgreSQL прошли 4 целевых теста и все 47 тестов unit, integration и API. Подтверждены сохранность баланса и истории B2, точность стоимости и ограничения связи. Итоговый запуск Docker Compose выполнит внешний скрипт. [ORM-модель](/home/norden/Documents/tz/app/infrastructure/postgres/credit_tables.py) · [Миграция](/home/norden/Documents/tz/migrations/versions/0002_generation_schema.py) · [Тесты](/home/norden/Documents/tz/tests/integration/test_generation_schema.py) Проверка: `docker compose up -d --wait db && docker compose run --build --rm -T api poetry run pytest -q tests/integration/test_generation_schema.py` (код 0).
2026-12-02  B3.2 B3.2 выполнена. CreateGeneration блокирует счёт и в одной транзакции списывает 10.00, сохраняет генерацию в статусе pending и записывает списание в историю. На изолированных схемах PostgreSQL подтверждены остаток 0.25 из 10.25, отказ при нехватке средств и полный откат при сбое сохранения. Прошли 7 целевых и 54 теста в общем прогоне. Итоговый запуск Docker Compose выполнит внешний скрипт. [CreateGeneration](/home/norden/Documents/tz/app/application/create_generation.py) · [Generation](/home/norden/Documents/tz/app/domain/generations.py) · [Account](/home/norden/Documents/tz/app/domain/credits.py) · [Порты](/home/norden/Documents/tz/app/application/ports.py) · [Адаптеры PostgreSQL](/home/norden/Documents/tz/app/infrastructure/postgres) · [Юнит-тесты](/home/norden/Documents/tz/tests/unit/test_create_generation.py) · [Интеграционные тесты](/home/norden/Documents/tz/tests/integration/test_create_generation.py) Проверка: `docker compose up -d --wait db && docker compose run --build --rm -T api poetry run pytest -q tests/unit/test_create_generation.py tests/integration/test_create_generation.py` (код 0).
2026-12-02  B3.3 B3.3 выполнен. `POST /generations` возвращает `201 Created` с `id`, `user_id`, `cost` и статусом `pending`, а при нехватке кредитов — `402`. [Маршрут](/home/norden/Documents/tz/app/presentation/http/generations.py) Два синхронизированных HTTP-запроса на последние 10 кредитов использовали разные соединения PostgreSQL и получили `201` и `402`. В базе подтверждены нулевой баланс, одна генерация и одно списание. [Тесты](/home/norden/Documents/tz/tests/api/test_generations.py) На изолированных схемах PostgreSQL прошли все 56 тестов unit, integration и API. Итоговый запуск Docker Compose выполнит внешний скрипт. Проверка: `docker compose up -d --wait db && docker compose run --build --rm -T api poetry run pytest -q tests/unit tests/integration tests/api` (код 0).

---

## B4

2026-12-02  B4.1 B4.1 выполнена. `Generation.complete` обрабатывает переходы из `pending`, сохраняет состояние при точном повторе и сообщает о конфликте при смене результата. Признак возврата выставляется только при переходе `pending → failed`. [Модель](/home/norden/Documents/tz/app/domain/generations.py) · [Тесты](/home/norden/Documents/tz/tests/unit/test_complete_generation.py) Локально прошли все 6 случаев таблицы переходов и все 21 юнит-тест. Итоговый запуск Docker Compose выполнит внешний скрипт. Проверка: `docker compose up -d --wait db && docker compose run --build --rm -T api poetry run pytest -q tests/unit/test_complete_generation.py` (код 0).
2026-12-02  B4.2 B4.2 выполнена. CompleteGeneration блокирует строку генерации и в одной транзакции сохраняет статус, восстанавливает баланс на сохранённую стоимость и записывает возврат. На изолированных схемах PostgreSQL прошли 4 целевых и 66 регрессионных тестов. Подтверждены полный откат при сбое и два пересекающихся complete(false) на разных соединениях. В истории остался один возврат, баланс восстановился ровно один раз. Итоговый запуск Docker Compose выполнит внешний скрипт. [Реализация](/home/norden/Documents/tz/app/application/complete_generation.py) · [Интеграционные тесты](/home/norden/Documents/tz/tests/integration/test_complete_generation.py) Проверка: `docker compose up -d --wait db && docker compose run --build --rm -T api poetry run pytest -q tests/integration/test_complete_generation.py` (код 0).

---

## Доработки

---

## Грабли

Строка на каждую граблю: `YYYY-MM-DD  урок · признак`. Полный разбор — в
`PROGRESS-archive.md`, секция `## Грабли — полные разборы`.

2026-12-02  Локальный Codex остановился из-за запрета пользовательских пространств имён · B1.2 получила `[!]` после ошибки `bwrap: loopback: Failed RTM_NEWADDR: Operation not permitted`.
