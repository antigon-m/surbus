"""Авторизация и анимация движения транспорта.

Идентификатор ревизии: 20261128_0006
Предыдущая ревизия: 20261128_0005
Дата создания: 2026-11-28

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# идентификаторы ревизии, используемые Alembic.
revision: str = "20261128_0006"
down_revision: str | None = "20261128_0005"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "web_users",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            autoincrement=True,
            nullable=False,
        ),
        sa.Column("login", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=False),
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_web_users")),
        sa.UniqueConstraint("login", name=op.f("uq_web_users_login")),
    )

    op.create_table(
        "web_user_sessions",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            autoincrement=True,
            nullable=False,
        ),
        sa.Column("token", sa.String(length=255), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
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
            ["user_id"],
            ["web_users.id"],
            name=op.f("fk_web_user_sessions_user_id_web_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_web_user_sessions")),
        sa.UniqueConstraint("token", name=op.f("uq_web_user_sessions_token")),
    )
    op.create_index(
        op.f("ix_web_user_sessions_user_id"),
        "web_user_sessions",
        ["user_id"],
        unique=False,
    )

    op.create_table(
        "vehicle_animations",
        sa.Column(
            "key",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            autoincrement=False,
            nullable=False,
        ),
        sa.Column("big_jump", sa.Boolean(), nullable=False),
        sa.Column("anim_points", sa.JSON(), nullable=False),
        sa.Column("gos_num", sa.String(length=64), nullable=True),
        sa.Column("nav_time", sa.String(length=64), nullable=True),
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
        sa.Column("device_code", sa.String(length=128), nullable=True),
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
        sa.PrimaryKeyConstraint("key", name=op.f("pk_vehicle_animations")),
    )
    op.create_index(
        op.f("ix_vehicle_animations_device_code"),
        "vehicle_animations",
        ["device_code"],
        unique=False,
    )
    op.create_index(
        op.f("ix_vehicle_animations_rid"),
        "vehicle_animations",
        ["rid"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_vehicle_animations_rid"), table_name="vehicle_animations")
    op.drop_index(
        op.f("ix_vehicle_animations_device_code"),
        table_name="vehicle_animations",
    )
    op.drop_table("vehicle_animations")
    op.drop_index(
        op.f("ix_web_user_sessions_user_id"),
        table_name="web_user_sessions",
    )
    op.drop_table("web_user_sessions")
    op.drop_table("web_users")
