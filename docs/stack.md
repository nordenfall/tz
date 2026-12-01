• Python 3.13 (slim)
• FastAPI
• PostgreSQL — asyncpg, Alembic, SQLAlchemy
• Redis
• Taskiq (через Redis) — фоновые задачи и очереди
Docker
• Gunicorn + Uvicorn workers
Poetry — управление зависимостями
• S3 (aioboto3) — хранение файлов
• pydantic_settings + pydantic — конфигурация и валидация
• JWT — аутентификация
Внешние интеграции (через httpx)
• RunPod
• Telegram
• Google
• NOWPayments
Архитектурные подходы
• Форматирование — Ruff
• DDD (Clean Architecture); entities — Pydantic-модели
• Modular Monolith — в будущем планируется миграция на микросервисы