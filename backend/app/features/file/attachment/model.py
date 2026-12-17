from datetime import datetime
from uuid import uuid4

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text, text
from sqlalchemy.dialects.mysql import DATETIME, LONGTEXT
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.features.file.attachment.schema import FileParseStatus, FileUploadStatus


class Attachment(Base):
    __tablename__ = "attachment"

    id: Mapped[str] = mapped_column(
        String(64), default=lambda: str(uuid4()), primary_key=True
    )
    user_id: Mapped[str] = mapped_column(
        ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True
    )
    conversation_id: Mapped[str | None] = mapped_column(
        ForeignKey("conversation.id", ondelete="CASCADE"), nullable=True, index=True
    )
    message_id: Mapped[str | None] = mapped_column(
        ForeignKey("message.id", name="fk_attachment_message", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_oss_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    parsed_content: Mapped[str | None] = mapped_column(
        Text().with_variant(LONGTEXT(), "mysql"), nullable=True
    )
    parsed_content_oss_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    upload_status: Mapped[FileUploadStatus] = mapped_column(
        Enum(
            FileUploadStatus,
            values_callable=lambda statuses: [status.value for status in statuses],
            native_enum=False,
            create_constraint=True,
            length=20,
            name="ck_attachment_upload_status",
        ),
        nullable=False,
        default=FileUploadStatus.PENDING,
        server_default=FileUploadStatus.PENDING.value,
    )
    parse_status: Mapped[FileParseStatus] = mapped_column(
        Enum(
            FileParseStatus,
            values_callable=lambda statuses: [status.value for status in statuses],
            native_enum=False,
            create_constraint=True,
            length=20,
            name="ck_attachment_parse_status",
        ),
        nullable=False,
        default=FileParseStatus.PENDING,
        server_default=FileParseStatus.PENDING.value,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True).with_variant(DATETIME(timezone=True, fsp=6), "mysql"),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP(6)"),
    )
