"""Add attachment table.

Revision ID: b9e24c638a51
Revises: 8f69d12670f3
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.mysql import DATETIME

revision: str = "b9e24c638a51"
down_revision: str | Sequence[str] | None = "8f69d12670f3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "attachment",
        sa.Column("id", sa.String(64), nullable=False),
        sa.Column("user_id", sa.String(64), nullable=False),
        sa.Column("conversation_id", sa.String(64), nullable=True),
        sa.Column("original_file_name", sa.String(255), nullable=False),
        sa.Column("file_oss_url", sa.Text(), nullable=True),
        sa.Column("parsed_content", sa.Text(), nullable=True),
        sa.Column("parsed_content_oss_url", sa.Text(), nullable=True),
        sa.Column(
            "upload_status", sa.String(20), server_default="pending", nullable=False
        ),
        sa.Column(
            "parse_status", sa.String(20), server_default="pending", nullable=False
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True).with_variant(
                DATETIME(timezone=True, fsp=6), "mysql"
            ),
            server_default=sa.text("CURRENT_TIMESTAMP(6)"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "upload_status IN ('pending', 'uploading', 'completed', 'failed')",
            name="ck_attachment_upload_status",
        ),
        sa.CheckConstraint(
            "parse_status IN ('pending', 'parsing', 'completed', 'failed')",
            name="ck_attachment_parse_status",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["conversation_id"], ["conversation.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_attachment_user_id", "attachment", ["user_id"])
    op.create_index("ix_attachment_conversation_id", "attachment", ["conversation_id"])


def downgrade() -> None:
    op.drop_table("attachment")
