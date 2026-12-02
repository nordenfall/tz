FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 \
    POETRY_NO_INTERACTION=1

WORKDIR /app

ARG PYPI_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple/
RUN pip install --no-cache-dir --index-url "$PYPI_INDEX_URL" poetry==2.5.2 poetry-plugin-export==1.9.0
COPY pyproject.toml poetry.lock ./
RUN poetry check --lock \
    && poetry export --with dev -o /tmp/requirements.txt \
    && poetry run python -m pip install --no-cache-dir --index-url "$PYPI_INDEX_URL" \
        --require-hashes --no-deps -r /tmp/requirements.txt \
    && rm /tmp/requirements.txt

COPY . .
RUN poetry install --only-root

CMD ["poetry", "run", "uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
