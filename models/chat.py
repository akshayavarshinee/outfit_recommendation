from pydantic import BaseModel
from typing import Optional


class TextChatRequest(BaseModel):
    text: str
    session_id: str


class ChatMessage(BaseModel):
    role: str  # "user" | "assistant"
    content: str
    session_id: Optional[str] = None
