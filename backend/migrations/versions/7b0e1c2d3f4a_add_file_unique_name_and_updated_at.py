"""Add file name uniqueness and update timestamp.

Revision ID: 7b0e1c2d3f4a
Revises: d36c910b4e72
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql


revision: str = "7b0e1c2d3f4a"
down_revision: str | Sequence[str] | None = "d36c910b4e72"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_unique_constraint("uq_file_file_name", "file", ["file_name"])
    op.add_column(
        "file",
        sa.Column(
            "updated_at",
            mysql.DATETIME(fsp=6),
            nullable=False,
            server_default=sa.text(
                "CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)"
            ),
        ),
    )
    op.execute("UPDATE `file` SET updated_at = created_at")


def downgrade() -> None:
    op.drop_constraint("uq_file_file_name", "file", type_="unique")
    op.drop_column("file", "updated_at")
