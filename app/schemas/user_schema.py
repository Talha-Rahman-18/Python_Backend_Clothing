
from pydantic import BaseModel, EmailStr, Field, ConfigDict
from typing import Literal, Optional


class UserCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class UserUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    email: Optional[EmailStr] = None


class UserResponse(BaseModel):
    id: str = Field(alias="_id")
    name: str
    email: EmailStr
    role: Literal["user", "admin"] = "user"
    is_blocked: bool = Field(default=False, alias="isBlocked")

    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True
    )

class UserListResponse(BaseModel):
    users: list[UserResponse]
    total: int
    page: int
    limit: int
    total_pages: int