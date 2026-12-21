"""Add an optional knowledge base ID to chunks.

Revision ID: a41f3c82de70
Revises: 447f27f27f7a
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a41f3c82de70"
down_revision: str | Sequence[str] | None = "447f27f27f7a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("chunk", sa.Column("knowledge_base_id", sa.String(64), nullable=True))


def downgrade() -> None:
    op.drop_column("chunk", "knowledge_base_id")
