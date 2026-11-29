"""Привести внешние ключи к типу первичных ключей (BigInteger).

Идентификатор ревизии: 20261128_0010
Предыдущая ревизия: 20261128_0009
Дата создания: 2026-11-28

В моделях внешний ключ наследует тип первичного ключа, а первичные ключи
объявлены как ``BigInteger`` (в SQLite — ``Integer`` через вариант типа).
Ранние миграции создали эти колонки явным ``Integer``, из-за чего
``alembic check`` на PostgreSQL показывал расхождение схемы с моделями.

В SQLite целочисленные типы имеют одинаковую ёмкость, поэтому изменение
там не требуется; миграция выполняется только на PostgreSQL.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# идентификаторы ревизии, используемые Alembic.
revision: str = "20261128_0010"
down_revision: str | None = "20261128_0009"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None

# Пары «таблица, колонка» и признак допустимости NULL.
_COLUMNS: tuple[tuple[str, str, bool], ...] = (
    ("route_subroutes", "route_id", False),
    ("route_points", "subroute_id", False),
    ("route_stations", "subroute_id", False),
    ("station_routes", "route_id", False),
    ("web_claims", "type_id", False),
    ("web_claims", "status_id", True),
    ("web_claim_images", "claim_id", False),
    ("web_user_sessions", "user_id", False),
)


def _alter_type(
    existing_type: sa.types.TypeEngine[int],
    new_type: sa.types.TypeEngine[int],
) -> None:
    """Сменить тип внешних ключей на заданный."""

    for table_name, column_name, nullable in _COLUMNS:
        op.alter_column(
            table_name,
            column_name,
            existing_type=existing_type,
            type_=new_type,
            existing_nullable=nullable,
        )


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    _alter_type(sa.Integer(), sa.BigInteger())


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    _alter_type(sa.BigInteger(), sa.Integer())
