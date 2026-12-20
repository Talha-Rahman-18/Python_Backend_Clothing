
from pydantic import BaseModel, Field
from typing import Any


class ChatRequest(BaseModel):
    message: str = Field(
        min_length=1,
        max_length=1000
    )

    conversation_id: str | None = None


class UIResponse(BaseModel):
    type: str = "text"
    data: dict[str, Any] | None = None


class ChatResponse(BaseModel):
    reply: str
    ui: UIResponse | None=None
    conversation_id: str
