"""Транспортный портал: прогнозы и расписания.

Идентификатор ревизии: 20261128_0002
Предыдущая ревизия: 20261128_0001
Дата создания: 2026-11-28

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# идентификаторы ревизии, используемые Alembic.
revision: str = "20261128_0002"
down_revision: str | None = "20261128_0001"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "vehicle_forecasts",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            autoincrement=True,
            nullable=False,
        ),
        sa.Column("device_code", sa.String(length=128), nullable=True),
        sa.Column("arrt", sa.Integer(), nullable=False),
        sa.Column("stid", sa.String(length=64), nullable=False),
        sa.Column("stname", sa.String(length=255), nullable=False),
        sa.Column("stdescr", sa.String(length=255), nullable=True),
        sa.Column("lat", sa.String(length=32), nullable=False),
        sa.Column("lng", sa.String(length=32), nullable=False),
        sa.Column("dir", sa.Integer(), nullable=False),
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_vehicle_forecasts")),
    )
    op.create_index(
        op.f("ix_vehicle_forecasts_device_code"),
        "vehicle_forecasts",
        ["device_code"],
        unique=False,
    )

    op.create_table(
        "station_forecasts",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            autoincrement=True,
            nullable=False,
        ),
        sa.Column("station_id", sa.Integer(), nullable=False),
        sa.Column("device_code", sa.String(length=128), nullable=False),
        sa.Column("route_id", sa.Integer(), nullable=False),
        sa.Column("route_short_name", sa.String(length=64), nullable=False),
        sa.Column("route_name", sa.String(length=255), nullable=False),
        sa.Column("route_number", sa.String(length=64), nullable=False),
        sa.Column("route_type_id", sa.Integer(), nullable=False),
        sa.Column("subroute_id", sa.Integer(), nullable=False),
        sa.Column("last_station", sa.String(length=255), nullable=False),
        sa.Column("where_go", sa.String(length=255), nullable=False),
        sa.Column("arrival_time_in_sec", sa.Integer(), nullable=False),
        sa.Column("type_id", sa.Integer(), nullable=False),
        sa.Column("vehicle_tag_ids", sa.JSON(), nullable=False),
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_station_forecasts")),
    )
    op.create_index(
        op.f("ix_station_forecasts_station_id"),
        "station_forecasts",
        ["station_id"],
        unique=False,
    )

    op.create_table(
        "station_schedules",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            autoincrement=True,
            nullable=False,
        ),
        sa.Column("schedule_element_id", sa.Integer(), nullable=False),
        sa.Column("station_id", sa.Integer(), nullable=False),
        sa.Column("route_id", sa.Integer(), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("time", sa.String(length=32), nullable=False),
        sa.Column("ord", sa.Integer(), nullable=False),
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_station_schedules")),
    )
    op.create_index(
        op.f("ix_station_schedules_lookup"),
        "station_schedules",
        ["station_id", "route_id", "date"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_station_schedules_lookup"), table_name="station_schedules")
    op.drop_table("station_schedules")
    op.drop_index(op.f("ix_station_forecasts_station_id"), table_name="station_forecasts")
    op.drop_table("station_forecasts")
    op.drop_index(op.f("ix_vehicle_forecasts_device_code"), table_name="vehicle_forecasts")
    op.drop_table("vehicle_forecasts")
