"""История GPS-наблюдений транспорта.

Идентификатор ревизии: 20261128_0009
Предыдущая ревизия: 071e410b5291
Дата создания: 2026-11-28

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# идентификаторы ревизии, используемые Alembic.
revision: str = "20261128_0009"
down_revision: str | None = "071e410b5291"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "vehicle_positions",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            autoincrement=True,
            nullable=False,
        ),
        sa.Column(
            "key",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.Column("device_code", sa.String(length=128), nullable=False),
        sa.Column("gos_num", sa.String(length=64), nullable=True),
        sa.Column("garage_num", sa.String(length=64), nullable=True),
        sa.Column("nav_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lat", sa.Float(), nullable=False),
        sa.Column("lng", sa.Float(), nullable=False),
        sa.Column("speed", sa.Integer(), nullable=False),
        sa.Column("dir", sa.Integer(), nullable=False),
        sa.Column("rid", sa.Integer(), nullable=False),
        sa.Column("srid", sa.Integer(), nullable=False),
        sa.Column("rtype", sa.String(length=64), nullable=True),
        sa.Column("rnum", sa.String(length=64), nullable=True),
        sa.Column("state_id", sa.Integer(), nullable=False),
        sa.Column("low_floor", sa.Boolean(), nullable=False),
        sa.Column("wifi", sa.Boolean(), nullable=False),
        sa.Column("flags", sa.Integer(), nullable=False),
        sa.Column("big_jump", sa.Boolean(), nullable=False),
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_vehicle_positions")),
        sa.UniqueConstraint(
            "device_code",
            "nav_time",
            name=op.f("uq_vehicle_positions_device_code_nav_time"),
        ),
    )
    op.create_index(
        op.f("ix_vehicle_positions_nav_time"),
        "vehicle_positions",
        ["nav_time"],
        unique=False,
    )
    op.create_index(
        op.f("ix_vehicle_positions_rid"),
        "vehicle_positions",
        ["rid"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_vehicle_positions_rid"), table_name="vehicle_positions")
    op.drop_index(op.f("ix_vehicle_positions_nav_time"), table_name="vehicle_positions")
    op.drop_table("vehicle_positions")
