"""Add conversation summary and message token columns.

Revision ID: 24600e9a0baa
Revises: c81e7a92d6f4
Create Date: 2026-12-01 16:03:44.439147

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "24600e9a0baa"
down_revision: Union[str, Sequence[str], None] = "c81e7a92d6f4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("conversation", sa.Column("summary", sa.Text(), nullable=True))
    op.add_column(
        "conversation",
        sa.Column("summarized_through_message_id", sa.String(64), nullable=True),
    )
    op.add_column("message", sa.Column("input_tokens", sa.Integer(), nullable=True))
    op.add_column("message", sa.Column("output_tokens", sa.Integer(), nullable=True))
    op.add_column("message", sa.Column("total_tokens", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("message", "total_tokens")
    op.drop_column("message", "output_tokens")
    op.drop_column("message", "input_tokens")
    op.drop_column("conversation", "summarized_through_message_id")
    op.drop_column("conversation", "summary")
