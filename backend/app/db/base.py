"""Декларативная база и общая конфигурация метаданных."""

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

# Явные соглашения об именовании делают имена ограничений детерминированными
# в SQLite и PostgreSQL, что необходимо для надёжных миграций Alembic.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Базовый класс для всех ORM-моделей."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)
