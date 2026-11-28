"""Маршруты транспортного портала.

Идентификатор ревизии: 20261128_0003
Предыдущая ревизия: 20261128_0002
Дата создания: 2026-11-28

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# идентификаторы ревизии, используемые Alembic.
revision: str = "20261128_0003"
down_revision: str | None = "20261128_0002"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "routes",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            autoincrement=True,
            nullable=False,
        ),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("number", sa.String(length=64), nullable=False),
        sa.Column("route_type_id", sa.Integer(), nullable=False),
        sa.Column("short_name", sa.String(length=64), nullable=False),
        sa.Column("from_station", sa.String(length=255), nullable=False),
        sa.Column("to_station", sa.String(length=255), nullable=False),
        sa.Column("type", sa.String(length=64), nullable=False),
        sa.Column("route_regular_type_id", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Integer(), nullable=False),
        sa.Column("length", sa.Float(), nullable=False),
        sa.Column("duration", sa.Float(), nullable=False),
        sa.Column("note", sa.String(length=1024), nullable=True),
        sa.Column("company_name", sa.String(length=255), nullable=False),
        sa.Column("price", sa.Float(), nullable=False),
        sa.Column("tags", sa.JSON(), nullable=False),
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_routes")),
    )
    op.create_index(op.f("ix_routes_name"), "routes", ["name"], unique=False)
    op.create_index(op.f("ix_routes_short_name"), "routes", ["short_name"], unique=False)

    op.create_table(
        "route_subroutes",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            autoincrement=True,
            nullable=False,
        ),
        sa.Column("route_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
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
            name=op.f("fk_route_subroutes_route_id_routes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_route_subroutes")),
    )
    op.create_index(
        op.f("ix_route_subroutes_route_id"),
        "route_subroutes",
        ["route_id"],
        unique=False,
    )

    op.create_table(
        "route_points",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            autoincrement=True,
            nullable=False,
        ),
        sa.Column("subroute_id", sa.Integer(), nullable=False),
        sa.Column("lat", sa.Float(), nullable=False),
        sa.Column("lng", sa.Float(), nullable=False),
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
            ["subroute_id"],
            ["route_subroutes.id"],
            name=op.f("fk_route_points_subroute_id_route_subroutes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_route_points")),
    )
    op.create_index(
        op.f("ix_route_points_subroute_id"),
        "route_points",
        ["subroute_id"],
        unique=False,
    )

    op.create_table(
        "route_stations",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            autoincrement=True,
            nullable=False,
        ),
        sa.Column("subroute_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=False),
        sa.Column("lat", sa.Float(), nullable=False),
        sa.Column("lng", sa.Float(), nullable=False),
        sa.Column("direction", sa.Integer(), nullable=False),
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
            ["subroute_id"],
            ["route_subroutes.id"],
            name=op.f("fk_route_stations_subroute_id_route_subroutes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_route_stations")),
    )
    op.create_index(
        op.f("ix_route_stations_subroute_id"),
        "route_stations",
        ["subroute_id"],
        unique=False,
    )

    op.create_table(
        "station_routes",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            autoincrement=True,
            nullable=False,
        ),
        sa.Column("station_id", sa.Integer(), nullable=False),
        sa.Column("route_id", sa.Integer(), nullable=False),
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
            name=op.f("fk_station_routes_route_id_routes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_station_routes")),
    )
    op.create_index(
        op.f("ix_station_routes_station_id"),
        "station_routes",
        ["station_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_station_routes_route_id"),
        "station_routes",
        ["route_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_station_routes_route_id"), table_name="station_routes")
    op.drop_index(op.f("ix_station_routes_station_id"), table_name="station_routes")
    op.drop_table("station_routes")
    op.drop_index(op.f("ix_route_stations_subroute_id"), table_name="route_stations")
    op.drop_table("route_stations")
    op.drop_index(op.f("ix_route_points_subroute_id"), table_name="route_points")
    op.drop_table("route_points")
    op.drop_index(op.f("ix_route_subroutes_route_id"), table_name="route_subroutes")
    op.drop_table("route_subroutes")
    op.drop_index(op.f("ix_routes_short_name"), table_name="routes")
    op.drop_index(op.f("ix_routes_name"), table_name="routes")
    op.drop_table("routes")
