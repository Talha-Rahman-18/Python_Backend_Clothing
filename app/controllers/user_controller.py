
import math

from bson import ObjectId
from pymongo.errors import DuplicateKeyError
from fastapi import HTTPException, status

from app.db import db
from app.models.user_model import UserModel
from app.schemas.user_schema import (
    UserCreate,
    UserUpdate,
    UserResponse,
    UserListResponse
)
from app.utils.security import hash_password


# Serialize MongoDB document
def serialize_user(user: dict) -> UserResponse:
    return UserResponse(
        id=str(user["_id"]),
        name=user["name"],
        email=user["email"],
        role=user.get("role", "user"),
        isBlocked=user.get("isBlocked", False)
    )


# Register user
async def create_user_controller(
    data: UserCreate
) -> UserResponse:

    user_data = data.model_dump()

    user_data["email"] = user_data["email"].lower()

    # Hash password before saving
    user_data["password"] = hash_password(
        user_data["password"]
    )

    # Validate complete database document
    validated_user = UserModel(**user_data)

    try:
        result = await db.users.insert_one(
            validated_user.model_dump()
        )

    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered"
        )

    user = await db.users.find_one({
        "_id": result.inserted_id
    })

    return serialize_user(user)


# Get current user's profile
async def get_my_profile_controller(
    user_id: str
) -> UserResponse:

    if not ObjectId.is_valid(user_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid user ID"
        )

    user = await db.users.find_one({
        "_id": ObjectId(user_id)
    })

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    return serialize_user(user)


# Get user by ID
async def get_user_controller(
    user_id: str
) -> UserResponse:

    return await get_my_profile_controller(user_id)


# Get all users with pagination
async def get_all_users_controller(
    page: int = 1,
    limit: int = 10
) -> UserListResponse:

    if page < 1 or limit < 1 or limit > 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid pagination values"
        )

    skip = (page - 1) * limit

    total = await db.users.count_documents({})

    cursor = (
        db.users.find()
        .sort("_id", -1)
        .skip(skip)
        .limit(limit)
    )

    documents = await cursor.to_list(
        length=limit
    )

    users = [
        serialize_user(user)
        for user in documents
    ]

    return UserListResponse(
        users=users,
        total=total,
        page=page,
        limit=limit,
        total_pages=math.ceil(total / limit)
    )


# Update user profile
async def update_user_controller(
    user_id: str,
    data: UserUpdate
) -> UserResponse:

    if not ObjectId.is_valid(user_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid user ID"
        )

    update_data = data.model_dump(
        exclude_unset=True,
        exclude_none=True
    )

    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No update data provided"
        )

    result = await db.users.update_one(
        {"_id": ObjectId(user_id)},
        {"$set": update_data}
    )

    if result.matched_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    updated_user = await db.users.find_one({
        "_id": ObjectId(user_id)
    })

    return serialize_user(updated_user)


# Block or unblock user
async def update_user_block_controller(
    user_id: str,
    is_blocked: bool
) -> UserResponse:

    if not ObjectId.is_valid(user_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid user ID"
        )

    result = await db.users.update_one(
        {"_id": ObjectId(user_id)},
        {
            "$set": {
                "isBlocked": is_blocked
            }
        }
    )

    if result.matched_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    updated_user = await db.users.find_one({
        "_id": ObjectId(user_id)
    })

    return serialize_user(updated_user)
