"""Rename the RAG document table and its references to file.

Revision ID: d36c910b4e72
Revises: 24600e9a0baa
"""

from alembic import op

revision = "d36c910b4e72"
down_revision = "24600e9a0baa"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.rename_table("document", "file")
    op.execute(
        "ALTER TABLE `file` "
        "RENAME INDEX ix_document_id TO ix_file_id, "
        "RENAME INDEX ix_document_user_id TO ix_file_user_id"
    )
    op.execute(
        "ALTER TABLE chunk "
        "RENAME COLUMN document_id TO file_id, "
        "RENAME INDEX ix_chunk_document_id TO ix_chunk_file_id, "
        "RENAME INDEX uq_chunk_document_index TO uq_chunk_file_index"
    )


def downgrade() -> None:
    op.execute(
        "ALTER TABLE chunk "
        "RENAME COLUMN file_id TO document_id, "
        "RENAME INDEX ix_chunk_file_id TO ix_chunk_document_id, "
        "RENAME INDEX uq_chunk_file_index TO uq_chunk_document_index"
    )
    op.execute(
        "ALTER TABLE `file` "
        "RENAME INDEX ix_file_id TO ix_document_id, "
        "RENAME INDEX ix_file_user_id TO ix_document_user_id"
    )
    op.rename_table("file", "document")
