
from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime, timezone
from bson import ObjectId
from typing import Any


class SessionModel(BaseModel):
    model_config = ConfigDict(
        arbitrary_types_allowed=True
    )

    userId: ObjectId

    refreshTokenHash: str = Field(
        min_length=20,
        max_length=255
    )

    expiresAt: datetime

    revoked: bool = False

    createdAt: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    updatedAt: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
