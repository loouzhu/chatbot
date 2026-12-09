"""Add embeddings to RAG chunks.

Revision ID: 8f69d12670f3
Revises: 7b0e1c2d3f4a
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "8f69d12670f3"
down_revision: str | Sequence[str] | None = "7b0e1c2d3f4a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "chunk", sa.Column("embedding", sa.JSON(none_as_null=True), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("chunk", "embedding")
