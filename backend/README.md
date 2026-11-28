# Surbus backend

FastAPI-сервис Surbus. Подробная документация — в [корневом README](../README.md).

## Быстрый старт

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
alembic upgrade head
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
alembic upgrade head
alembic revision --autogenerate -m "describe change"
alembic check   # убедиться, что модели и миграции согласованы
```
