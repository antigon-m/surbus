.PHONY: install run run-tunneled docker-up docker-down lint format test test-cov migrate revision reset-db db-check seed-demo collect collect-once collect-tunneled collect-once-tunneled

# Опции обёртки scripts.tunneled (нужны, только если VPN перекрывает прямой TCP
# до удалённого PostgreSQL). Пример:
#   make run-tunneled BIND_DEVICE=wlan0 BIND_ADDRESS=10.42.0.190
BIND_DEVICE ?=
BIND_ADDRESS ?=
TUNNEL_FLAGS = $(if $(BIND_DEVICE),--bind-device $(BIND_DEVICE),) $(if $(BIND_ADDRESS),--bind-address $(BIND_ADDRESS),)

# Docker-развёртывание описано в корне репозитория (один контейнер: nginx + API).
ROOT_DIR := $(CURDIR)/..
COMPOSE = docker compose -f "$(ROOT_DIR)/docker-compose.yml"

install:
	python -m pip install -e ".[dev]"

run:
	uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

run-tunneled:
	python -m scripts.tunneled $(TUNNEL_FLAGS) -- uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

docker-up:
	$(COMPOSE) up -d --build

docker-down:
	$(COMPOSE) down

lint:
	ruff check app tests scripts
	mypy app scripts

format:
	ruff format app tests scripts
	ruff check --fix app tests scripts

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

collect:
	python -m app.cli collect

collect-once:
	python -m app.cli collect --once

collect-tunneled:
	python -m scripts.tunneled $(TUNNEL_FLAGS) -- python -m app.cli collect

collect-once-tunneled:
	python -m scripts.tunneled $(TUNNEL_FLAGS) -- python -m app.cli collect --once
