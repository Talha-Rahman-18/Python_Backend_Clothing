
from pydantic import BaseModel, Field, EmailStr, ConfigDict
from typing import Literal

from app.db import db

users_collection = db["users"]
cart_collection = db["carts"]


async def create_indexes():
    await users_collection.create_index(
        "email",
        unique=True
    )
    await cart_collection.create_index(
        "userId",
        unique=True
    )

    await db.conversations.create_index([
        ("userId", 1),
        ("updatedAt", -1)
    ])

class UserModel(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True
    )

    name: str = Field(
        min_length=2,
        max_length=100
    )

    email: EmailStr

    password: str = Field(
        min_length=8,
        max_length=128
    )

    role: Literal["user", "admin"] = "user"

    isBlocked: bool = False
 