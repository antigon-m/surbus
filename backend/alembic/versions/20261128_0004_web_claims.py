"""Оценки обращений пользователей.

Идентификатор ревизии: 20261128_0004
Предыдущая ревизия: 20261128_0003
Дата создания: 2026-11-28

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# идентификаторы ревизии, используемые Alembic.
revision: str = "20261128_0004"
down_revision: str | None = "20261128_0003"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "web_claim_votes",
        sa.Column(
            "id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            autoincrement=True,
            nullable=False,
        ),
        sa.Column("wuid", sa.Integer(), nullable=False),
        sa.Column("web_claim_id", sa.Integer(), nullable=False),
        sa.Column("value", sa.Integer(), nullable=False),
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
        sa.CheckConstraint(
            "value IN (-1, 1)",
            name=op.f("ck_web_claim_votes_value"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_web_claim_votes")),
        sa.UniqueConstraint("wuid", "web_claim_id", name=op.f("uq_web_claim_votes_wuid")),
    )
    op.create_index(
        op.f("ix_web_claim_votes_web_claim_id"),
        "web_claim_votes",
        ["web_claim_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_web_claim_votes_web_claim_id"),
        table_name="web_claim_votes",
    )
    op.drop_table("web_claim_votes")
