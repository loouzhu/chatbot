"""Rename the attachment file name column.

Revision ID: e4a7d15c0b62
Revises: b9e24c638a51
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e4a7d15c0b62"
down_revision: str | Sequence[str] | None = "b9e24c638a51"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column(
        "attachment",
        "original_file_name",
        new_column_name="file_name",
        existing_type=sa.String(255),
        existing_nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        "attachment",
        "file_name",
        new_column_name="original_file_name",
        existing_type=sa.String(255),
        existing_nullable=False,
    )
