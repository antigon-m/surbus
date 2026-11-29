"""Сезоны и варианты эталонных расписаний.

Идентификатор ревизии: 20261129_0011
Предыдущая ревизия: 20261128_0010
Дата создания: 2026-11-29

Модели ``Season`` и ``ScheduleVariant`` пришли из ветки эталонных расписаний,
но их миграция не попала в цепочку: аналитика обращалась к несуществующей
таблице ``schedule_variants`` и падала с ошибкой. Ревизия создаёт недостающие
таблицы и перенаправляет внешний ключ ``reference_schedules.trip_id`` с
устаревшей ``trip_variants`` на ``schedule_variants``. Устаревшие таблицы
(``day_types``, ``trips``, ``trip_variants``) остаются: модели сохраняют их для
обратной совместимости, а данные (если они есть) переносятся с сохранением
идентификаторов.
"""

import datetime as dt
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# идентификаторы ревизии, используемые Alembic.
revision: str = "20261129_0011"
down_revision: str | None = "20261128_0010"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None

_SERVICE_SEASON_NAME = "Портал"
_SERVICE_SEASON_START = dt.date(2000, 1, 1)
_SERVICE_SEASON_END = dt.date(2100, 12, 31)


def _flags_for_day_type(name: str | None) -> dict[str, bool]:
    """Сопоставить название типа дня устаревшей схемы с флагами варианта."""

    value = (name or "").strip().lower()
    labor = any(token in value for token in ("будн", "рабоч", "labor", "weekday"))
    saturday = "суб" in value or "satur" in value
    sunday = any(token in value for token in ("воск", "празд", "holiday", "sunday"))
    if not (labor or saturday or sunday):
        # Неизвестный тип дня считаем будничным, чтобы не потерять рейс.
        labor = True
    return {
        "is_for_labor_days": labor,
        "is_for_saturdays": saturday,
        "is_for_sundays_holydays": sunday,
    }


def _copy_legacy_variants() -> None:
    """Перенести ``trip_variants`` в ``schedule_variants`` перед сменой ключа.

    На боевой БД устаревшие таблицы пусты, но миграция не должна терять данные,
    если старый импорт успел их записать. Идентификаторы вариантов сохраняются,
    поэтому ссылки ``reference_schedules.trip_id`` остаются валидными.
    """

    if op.get_context().as_sql:
        # В офлайн-режиме нет соединения: перенос данных выполняется только при
        # реальном применении ревизии.
        return

    bind = op.get_bind()
    trip_variants = sa.table(
        "trip_variants",
        sa.column("id", sa.BigInteger()),
        sa.column("route_id", sa.BigInteger()),
        sa.column("day_type_id", sa.BigInteger()),
        sa.column("start_time", sa.DateTime()),
    )
    day_types = sa.table(
        "day_types",
        sa.column("id", sa.BigInteger()),
        sa.column("name", sa.String()),
    )
    rows = bind.execute(
        sa.select(
            trip_variants.c.id,
            trip_variants.c.route_id,
            trip_variants.c.start_time,
            day_types.c.name,
        ).select_from(
            trip_variants.join(day_types, trip_variants.c.day_type_id == day_types.c.id)
        )
    ).all()
    if not rows:
        return

    seasons = sa.table(
        "seasons",
        sa.column("id", sa.BigInteger()),
        sa.column("name", sa.String()),
        sa.column("start_date", sa.Date()),
        sa.column("end_date", sa.Date()),
    )
    season_id = bind.execute(
        sa.select(seasons.c.id).where(seasons.c.name == _SERVICE_SEASON_NAME)
    ).scalar()
    if season_id is None:
        bind.execute(
            seasons.insert().values(
                name=_SERVICE_SEASON_NAME,
                start_date=_SERVICE_SEASON_START,
                end_date=_SERVICE_SEASON_END,
            )
        )
        season_id = bind.execute(
            sa.select(seasons.c.id).where(seasons.c.name == _SERVICE_SEASON_NAME)
        ).scalar()

    variants = sa.table(
        "schedule_variants",
        sa.column("id", sa.BigInteger()),
        sa.column("route_id", sa.BigInteger()),
        sa.column("season_id", sa.BigInteger()),
        sa.column("start_time", sa.Time()),
        sa.column("is_for_labor_days", sa.Boolean()),
        sa.column("is_for_saturdays", sa.Boolean()),
        sa.column("is_for_sundays_holydays", sa.Boolean()),
    )
    payload = [
        {
            "id": variant_id,
            "route_id": route_id,
            "season_id": season_id,
            "start_time": start_time.time() if isinstance(start_time, dt.datetime) else start_time,
            **_flags_for_day_type(day_type_name),
        }
        for variant_id, route_id, start_time, day_type_name in rows
    ]
    bind.execute(variants.insert(), payload)
    if bind.dialect.name == "postgresql":
        # Явные идентификаторы не сдвигают последовательность — выравниваем её,
        # чтобы следующий импорт расписаний не получил конфликт ключей.
        bind.execute(
            sa.text(
                "SELECT setval(pg_get_serial_sequence('schedule_variants', 'id'), "
                "(SELECT COALESCE(MAX(id), 1) FROM schedule_variants))"
            )
        )


def _create_seasons() -> None:
    op.create_table(
        "seasons",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            autoincrement=True,
            nullable=False,
        ),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_seasons")),
        sa.UniqueConstraint("name", name=op.f("uq_seasons_name")),
    )


def _create_schedule_variants() -> None:
    op.create_table(
        "schedule_variants",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            autoincrement=True,
            nullable=False,
        ),
        sa.Column("route_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column(
            "season_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.Column("is_for_labor_days", sa.Boolean(), nullable=False),
        sa.Column("is_for_saturdays", sa.Boolean(), nullable=False),
        sa.Column("is_for_sundays_holydays", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["route_id"],
            ["routes.id"],
            name=op.f("fk_schedule_variants_route_id_routes"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["season_id"],
            ["seasons.id"],
            name=op.f("fk_schedule_variants_season_id_seasons"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_schedule_variants")),
    )
    with op.batch_alter_table("schedule_variants", schema=None) as batch_op:
        batch_op.create_index("ix_schedule_variants_route_id", ["route_id"], unique=False)
        batch_op.create_index("ix_schedule_variants_season_id", ["season_id"], unique=False)


def _repoint_reference_schedule_fk() -> None:
    """Направить ``reference_schedules.trip_id`` на ``schedule_variants``."""

    with op.batch_alter_table("reference_schedules", schema=None) as batch_op:
        batch_op.drop_constraint(
            "fk_reference_schedules_trip_id_trip_variants",
            type_="foreignkey",
        )
        batch_op.create_foreign_key(
            "fk_reference_schedules_trip_id_schedule_variants",
            "schedule_variants",
            ["trip_id"],
            ["id"],
            ondelete="CASCADE",
        )


def upgrade() -> None:
    _create_seasons()
    _create_schedule_variants()
    _copy_legacy_variants()
    _repoint_reference_schedule_fk()


def downgrade() -> None:
    # При откате ссылки на новые варианты не могут существовать в старой схеме.
    op.execute(
        "DELETE FROM reference_schedules "
        "WHERE trip_id NOT IN (SELECT id FROM trip_variants)"
    )
    with op.batch_alter_table("reference_schedules", schema=None) as batch_op:
        batch_op.drop_constraint(
            "fk_reference_schedules_trip_id_schedule_variants",
            type_="foreignkey",
        )
        batch_op.create_foreign_key(
            "fk_reference_schedules_trip_id_trip_variants",
            "trip_variants",
            ["trip_id"],
            ["id"],
            ondelete="CASCADE",
        )

    with op.batch_alter_table("schedule_variants", schema=None) as batch_op:
        batch_op.drop_index("ix_schedule_variants_season_id")
        batch_op.drop_index("ix_schedule_variants_route_id")
    op.drop_table("schedule_variants")
    op.drop_table("seasons")
