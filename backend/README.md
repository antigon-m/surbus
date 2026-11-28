# Surbus backend

FastAPI-сервис Surbus. Подробная документация — в [корневом README](../README.md).

## Быстрый старт

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
python -m alembic upgrade head
python -m app.cli seed-demo   # необязательно: демонстрационные данные
uvicorn app.main:app --reload
```

Swagger UI: <http://127.0.0.1:8000/docs>, ReDoc: <http://127.0.0.1:8000/redoc>.

## Проверки

```bash
make test
make lint
```

## Миграции

```bash
python -m alembic upgrade head
python -m alembic revision --autogenerate -m "describe change"
python -m alembic check   # убедиться, что модели и миграции согласованы
```

Относительный путь SQLite (`sqlite+aiosqlite:///./surbus.db`) разрешается от
каталога `backend`, а не от текущего каталога, поэтому база не зависит от
того, откуда запущены приложение и миграции. Для SQLite включена проверка
внешних ключей (`PRAGMA foreign_keys=ON`).
