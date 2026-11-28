"""Обращения пользователей и дорожные события.

Идентификатор ревизии: 20261128_0005
Предыдущая ревизия: 20261128_0004
Дата создания: 2026-11-28

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# идентификаторы ревизии, используемые Alembic.
revision: str = "20261128_0005"
down_revision: str | None = "20261128_0004"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "web_claim_types",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            autoincrement=True,
            nullable=False,
        ),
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_web_claim_types")),
        sa.UniqueConstraint("name", name=op.f("uq_web_claim_types_name")),
    )

    op.create_table(
        "web_claim_statuses",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            autoincrement=True,
            nullable=False,
        ),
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_web_claim_statuses")),
        sa.UniqueConstraint("name", name=op.f("uq_web_claim_statuses_name")),
    )

    op.create_table(
        "web_claims",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            autoincrement=True,
            nullable=False,
        ),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("content", sa.Text(), nullable=True),
        sa.Column("contact_email", sa.String(length=255), nullable=True),
        sa.Column("wuid", sa.Integer(), nullable=False),
        sa.Column("type_id", sa.Integer(), nullable=False),
        sa.Column("status_id", sa.Integer(), nullable=True),
        sa.Column("lat", sa.Float(), nullable=False),
        sa.Column("lng", sa.Float(), nullable=False),
        sa.Column("response", sa.Text(), nullable=True),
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
            ["status_id"],
            ["web_claim_statuses.id"],
            name=op.f("fk_web_claims_status_id_web_claim_statuses"),
        ),
        sa.ForeignKeyConstraint(
            ["type_id"],
            ["web_claim_types.id"],
            name=op.f("fk_web_claims_type_id_web_claim_types"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_web_claims")),
    )
    op.create_index(
        op.f("ix_web_claims_created_at"),
        "web_claims",
        ["created_at"],
        unique=False,
    )
    op.create_index(op.f("ix_web_claims_wuid"), "web_claims", ["wuid"], unique=False)

    op.create_table(
        "web_claim_images",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            autoincrement=True,
            nullable=False,
        ),
        sa.Column("claim_id", sa.Integer(), nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=True),
        sa.Column("content_type", sa.String(length=255), nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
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
            ["claim_id"],
            ["web_claims.id"],
            name=op.f("fk_web_claim_images_claim_id_web_claims"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_web_claim_images")),
    )
    op.create_index(
        op.f("ix_web_claim_images_claim_id"),
        "web_claim_images",
        ["claim_id"],
        unique=False,
    )

    op.create_table(
        "road_events",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            autoincrement=True,
            nullable=False,
        ),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("type_id", sa.Integer(), nullable=False),
        sa.Column("lat", sa.Float(), nullable=False),
        sa.Column("lng", sa.Float(), nullable=False),
        sa.Column("web_user_id", sa.Integer(), nullable=False),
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_road_events")),
    )
    op.create_index(
        op.f("ix_road_events_type_id"),
        "road_events",
        ["type_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_road_events_web_user_id"),
        "road_events",
        ["web_user_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_road_events_web_user_id"), table_name="road_events")
    op.drop_index(op.f("ix_road_events_type_id"), table_name="road_events")
    op.drop_table("road_events")
    op.drop_index(op.f("ix_web_claim_images_claim_id"), table_name="web_claim_images")
    op.drop_table("web_claim_images")
    op.drop_index(op.f("ix_web_claims_wuid"), table_name="web_claims")
    op.drop_index(op.f("ix_web_claims_created_at"), table_name="web_claims")
    op.drop_table("web_claims")
    op.drop_table("web_claim_statuses")
    op.drop_table("web_claim_types")
