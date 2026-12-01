import enum


CONVERSATION_TITLE_MAX_LENGTH = 64
DEFAULT_CONVERSATION_TITLE = "新对话"


class MessageRole(str, enum.Enum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"
    TOOL = "tool"


class MessageStatus(str, enum.Enum):
    CREATED = "created"
    GENERATING = "generating"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class MessageActiveStatus(str, enum.Enum):
    CREATED = "created"
    GENERATING = "generating"


class MessageTerminalStatus(str, enum.Enum):
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
