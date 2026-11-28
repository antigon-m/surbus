.PHONY: install run docker-up docker-down lint format test test-cov migrate revision reset-db db-check seed-demo

install:
	python -m pip install -e ".[dev]"

run:
	uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

docker-up:
	docker compose up -d --build

docker-down:
	docker compose down

lint:
	ruff check app tests
	mypy app

format:
	ruff format app tests
	ruff check --fix app tests

test:
	pytest

test-cov:
	pytest --cov=app --cov-report=term-missing --cov-report=html

migrate:
	python -m alembic upgrade head

revision:
	python -m alembic revision --autogenerate -m "$(m)"

reset-db:
	python -m alembic downgrade base && python -m alembic upgrade head

db-check:
	python -m alembic current
	python -m alembic check

seed-demo:
	python -m app.cli seed-demo
