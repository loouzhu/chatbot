import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from fastapi.testclient import TestClient

from app.core.exceptions import AppException
from app.db.session import get_db
from app.features.auth.dependence import get_current_user
from app.features.chat.constant import MessageRole
from app.features.chat.repository import ChatRepository
from app.features.chat.service import ChatService
from app.features.file.attachment.schema import FileParseStatus, FileUploadStatus
from app.features.file.attachment.service import upload_attachment
from app.main import create_app


class AttachmentUploadTests(unittest.TestCase):
    def setUp(self):
        app = create_app()
        app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id="user")
        self.db = Mock(commit=AsyncMock())
        app.dependency_overrides[get_db] = lambda: self.db
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def upload(self, name, content):
        return self.client.post(
            "/conversation/chat/attachment", files={"file": (name, content)}
        )

    def test_conversation_access_is_checked_before_upload(self):
        with (
            patch(
                "app.features.file.attachment.router.require_conversation_access",
                side_effect=AppException("无权访问该对话", 403),
            ),
            patch("app.features.file.attachment.router.upload_attachment") as upload,
        ):
            response = self.upload("notes.txt", b"hello")
        self.assertEqual(response.status_code, 403)
        upload.assert_not_awaited()

    def test_unsupported_file_type_is_rejected_before_oss_upload(self):
        with (
            patch("app.features.file.attachment.router.require_conversation_access"),
            patch("app.features.file.attachment.service.OSSService") as oss,
        ):
            response = self.upload("notes.txt", b"\xff\xff")
        self.assertEqual(response.status_code, 400)
        oss.assert_not_called()

    def test_upload_returns_metadata_and_keeps_attachment_unbound(self):
        oss = SimpleNamespace(
            store_origin_file=AsyncMock(),
            get_file_url=AsyncMock(return_value="https://example.invalid/object"),
            delete_origin_file=AsyncMock(),
        )
        with (
            patch("app.features.file.attachment.router.require_conversation_access"),
            patch("app.features.file.attachment.service.OSSService", return_value=oss),
            patch(
                "app.features.file.attachment.service.file_parse",
                return_value=[SimpleNamespace(content="parsed attachment")],
            ),
        ):
            response = self.upload("notes.txt", b"hello")
        self.assertEqual(response.status_code, 201)
        attachment = self.db.add.call_args.args[0]
        self.assertEqual(response.json(), {
            "id": attachment.id, "file_name": "notes.txt",
            "upload_status": "completed", "parse_status": "completed",
        })
        self.assertEqual(attachment.conversation_id, "chat")
        self.assertEqual(attachment.parsed_content, "parsed attachment")
        self.assertIsNone(attachment.message_id)
        self.db.commit.assert_awaited_once()
        oss.store_origin_file.assert_awaited_once()


class AttachmentMessageTests(unittest.IsolatedAsyncioTestCase):
    async def test_upload_removes_oss_object_when_attachment_save_fails(self):
        db = Mock(commit=AsyncMock(side_effect=RuntimeError("save failed")))
        file = SimpleNamespace(filename="notes.txt", file=object(), seek=AsyncMock())
        oss = SimpleNamespace(
            store_origin_file=AsyncMock(),
            get_file_url=AsyncMock(return_value="https://example.invalid/object"),
            delete_origin_file=AsyncMock(),
        )
        with (
            patch("app.features.file.attachment.service.get_file_type"),
            patch("app.features.file.attachment.service.OSSService", return_value=oss),
            patch(
                "app.features.file.attachment.service.file_parse",
                return_value=[SimpleNamespace(content="parsed attachment")],
            ),
        ):
            with self.assertRaisesRegex(RuntimeError, "save failed"):
                await upload_attachment(
                    file, user_id="user", conversation_id="chat", db=db
                )
        object_key = oss.store_origin_file.await_args.args[1]
        oss.delete_origin_file.assert_awaited_once_with(object_key)

    async def test_attachment_content_counts_towards_user_message_budget(self):
        attachment = SimpleNamespace(
            id="file", file_name="notes.txt", parsed_content="attachment text",
            message_id=None, upload_status=FileUploadStatus.COMPLETED,
            parse_status=FileParseStatus.COMPLETED,
        )
        repository = SimpleNamespace(
            db=object(), get_history_messages=AsyncMock(return_value=[]),
            add_message=AsyncMock(), set_title=AsyncMock(),
        )
        client = SimpleNamespace(context_window=300, max_output_len=100, model="test")
        conversation = SimpleNamespace(id="chat", summary=None)
        service = ChatService(repository, client)
        with (
            patch(
                "app.features.chat.service.require_conversation_access",
                return_value=conversation,
            ),
            patch("app.features.chat.service.get_input_token", len),
            patch(
                "app.features.chat.service.AttachmentRepository.get_by_ids",
                return_value=[attachment],
            ) as lookup,
            patch.object(service, "_prepare_long_term_memory", return_value=(None, 0)),
            patch.object(service, "_prepare_knowledge_info", return_value=([], 0)),
        ):
            context = await service._prepare_messages(
                "question", "chat", "user", attachment_ids=["file"]
            )
        lookup.assert_awaited_once_with(
            ("file",), user_id="user", conversation_id="chat"
        )
        saved = repository.add_message.call_args
        self.assertEqual(saved.args[0].content, "question")
        self.assertEqual(saved.kwargs, {"attachment_ids": ("file",), "user_id": "user"})
        self.assertEqual(len(context.messages), 1)
        message = context.messages[0]
        self.assertEqual(message.role, MessageRole.USER)
        self.assertIn("notes.txt", message.content)
        self.assertIn("attachment text", message.content)
        self.assertEqual(context.used_token, len(message.content))
        self.assertEqual(context.rest_token, 200 - len(message.content))

    async def test_attachment_from_another_conversation_cannot_be_sent(self):
        repository = SimpleNamespace(db=object(), add_message=AsyncMock())
        client = SimpleNamespace(context_window=300, max_output_len=100, model="test")
        with (
            patch("app.features.chat.service.require_conversation_access"),
            patch("app.features.chat.service.get_input_token", len),
            patch(
                "app.features.chat.service.AttachmentRepository.get_by_ids",
                return_value=[],
            ),
        ):
            with self.assertRaises(AppException) as raised:
                await ChatService(repository, client)._prepare_messages(
                    "question", "chat", "user", attachment_ids=["file"]
                )
        self.assertEqual(raised.exception.code, 404)
        repository.add_message.assert_not_awaited()

    async def test_binding_conflict_rolls_back_message(self):
        db = Mock(
            flush=AsyncMock(),
            execute=AsyncMock(return_value=SimpleNamespace(rowcount=0)),
            commit=AsyncMock(),
            rollback=AsyncMock(),
        )
        message = SimpleNamespace(id="message", conversation_id="chat")
        with self.assertRaises(AppException) as raised:
            await ChatRepository(db).add_message(
                message, attachment_ids=["file"], user_id="user"
            )
        self.assertEqual(raised.exception.code, 409)
        db.add.assert_called_once_with(message)
        db.flush.assert_awaited_once()
        db.rollback.assert_awaited_once()
        db.commit.assert_not_awaited()
