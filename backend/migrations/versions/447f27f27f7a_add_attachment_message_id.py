"""Associate attachments with messages and accommodate long parsed documents.

Revision ID: 447f27f27f7a
Revises: e4a7d15c0b62
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision: str = "447f27f27f7a"
down_revision: str | Sequence[str] | None = "e4a7d15c0b62"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("attachment", sa.Column("message_id", sa.String(64), nullable=True))
    op.create_index("ix_attachment_message_id", "attachment", ["message_id"])
    op.create_foreign_key(
        "fk_attachment_message",
        "attachment",
        "message",
        ["message_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.alter_column(
        "attachment",
        "parsed_content",
        existing_type=sa.Text(),
        type_=sa.Text().with_variant(mysql.LONGTEXT(), "mysql"),
        existing_nullable=True,
    )


def downgrade() -> None:
    op.alter_column(
        "attachment",
        "parsed_content",
        existing_type=sa.Text().with_variant(mysql.LONGTEXT(), "mysql"),
        type_=sa.Text(),
        existing_nullable=True,
    )
    op.drop_constraint("fk_attachment_message", "attachment", type_="foreignkey")
    op.drop_index("ix_attachment_message_id", table_name="attachment")
    op.drop_column("attachment", "message_id")
