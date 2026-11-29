"""Перенос данных из локальной SQLite в PostgreSQL.

Скрипт копирует все таблицы ``Base.metadata`` в порядке зависимостей внешних
ключей и сбрасывает последовательности автоинкрементных идентификаторов.
Схема целевой БД должна быть создана заранее::

    alembic upgrade head

Использование::

    python -m scripts.migrate_sqlite_to_postgres \
        --source surbus.db \
        --target postgresql+psycopg://postgres:secret@host:5432/surbus \
        --truncate

``--truncate`` предварительно очищает целевые таблицы, поэтому скрипт можно
запускать повторно. Без него данные добавляются к существующим и при
конфликте первичных ключей будет ошибка.
"""

import argparse
import sys
from typing import Any

import sqlalchemy as sa
from sqlalchemy import Engine, create_engine, inspect, select, text

from app.db import models  # noqa: F401  (регистрирует модели в метаданных)
from app.db.base import Base


def _target_engine(url: str) -> Engine:
    """Создать движок целевой БД с единым часовым поясом UTC."""

    if url.startswith("postgresql"):
        return create_engine(url, connect_args={"options": "-c timezone=UTC"})
    return create_engine(url)


def _existing_tables(engine: Engine) -> set[str]:
    """Имена таблиц, реально присутствующих в БД."""

    return set(inspect(engine).get_table_names())


def _truncate(target: Engine, table_names: list[str]) -> None:
    """Очистить целевые таблицы и сбросить счётчики идентификаторов."""

    if not table_names:
        return
    listing = ", ".join(f'"{name}"' for name in table_names)
    with target.begin() as connection:
        connection.execute(text(f"TRUNCATE TABLE {listing} RESTART IDENTITY CASCADE"))


def _copy_table(source: Engine, target: Engine, table: sa.Table) -> int:
    """Скопировать строки одной таблицы."""

    with source.connect() as connection:
        rows: list[dict[str, Any]] = [
            dict(row._mapping) for row in connection.execute(select(table))
        ]
    if not rows:
        return 0
    with target.begin() as connection:
        connection.execute(table.insert(), rows)
    return len(rows)


def _reset_sequences(target: Engine, tables: list[sa.Table]) -> None:
    """Синхронизировать последовательности с максимальными идентификаторами."""

    with target.begin() as connection:
        for table in tables:
            primary_key = list(table.primary_key.columns)
            if len(primary_key) != 1:
                continue
            column = primary_key[0]
            if not isinstance(column.type, (sa.Integer, sa.BigInteger)):
                continue
            sequence = connection.execute(
                text("select pg_get_serial_sequence(:table, :column)"),
                {"table": table.name, "column": column.name},
            ).scalar()
            if not sequence:
                continue
            maximum = connection.execute(
                text(f'select max("{column.name}") from "{table.name}"')
            ).scalar()
            if maximum is None:
                continue
            connection.execute(
                text("select setval(:sequence, :value, true)"),
                {"sequence": sequence, "value": maximum},
            )


def migrate(source_url: str, target_url: str, *, truncate: bool) -> None:
    """Перенести все таблицы из источника в цель."""

    source = create_engine(source_url)
    target = _target_engine(target_url)

    source_tables = _existing_tables(source)
    target_tables = _existing_tables(target)
    tables = [table for table in Base.metadata.sorted_tables if table.name != "alembic_version"]

    missing_in_target = [table.name for table in tables if table.name not in target_tables]
    if missing_in_target:
        raise RuntimeError(
            "В целевой БД нет таблиц: "
            + ", ".join(missing_in_target)
            + ". Выполните `alembic upgrade head`."
        )

    if truncate:
        _truncate(target, [table.name for table in tables])

    copied = 0
    for table in tables:
        if table.name not in source_tables:
            print(f"  {table.name}: нет в источнике, пропуск")
            continue
        count = _copy_table(source, target, table)
        copied += count
        print(f"  {table.name}: {count}")

    _reset_sequences(target, tables)

    source.dispose()
    target.dispose()
    print(f"Перенесено строк: {copied}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Перенос данных SQLite → PostgreSQL.")
    parser.add_argument("--source", default="sqlite:///surbus.db", help="URL источника.")
    parser.add_argument("--target", required=True, help="URL целевой БД.")
    parser.add_argument(
        "--truncate",
        action="store_true",
        help="Очистить целевые таблицы перед копированием.",
    )
    args = parser.parse_args(argv)
    migrate(args.source, args.target, truncate=args.truncate)
    return 0


if __name__ == "__main__":
    sys.exit(main())
