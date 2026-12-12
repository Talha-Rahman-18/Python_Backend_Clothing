
import hashlib
import jwt

from datetime import datetime, timedelta, timezone

from bson import ObjectId
from fastapi import HTTPException, status
from pymongo.errors import DuplicateKeyError

from app.db import db
from app.models.user_model import UserModel
from app.schemas.auth_schema import RegisterRequest, LoginRequest
from app.utils.security import hash_password, verify_password
from app.utils.token_utils import (
    create_access_token,
    create_refresh_token,
    verify_token,
    REFRESH_TOKEN_EXPIRE_DAYS
)


# -----------------------------------------
# HELPER FUNCTIONS
# -----------------------------------------

def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def serialize_auth_user(user: dict) -> dict:
    return {
        "id": str(user["_id"]),
        "name": user["name"],
        "email": user["email"],
        "role": user.get("role", "user"),
        "isBlocked": user.get("isBlocked", False)
    }


async def get_active_refresh_session(refresh_token: str):
    """
    Verify refresh JWT, user and matching active MongoDB session.
    """

    try:
        payload = verify_token(refresh_token)
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired refresh token"
        )

    if payload.get("type") != "refresh":
        raise HTTPException(
            status_code=401,
            detail="Invalid token type"
        )

    user_id = payload.get("sub")
    session_id = payload.get("sid")

    if (
        not isinstance(user_id, str)
        or not isinstance(session_id, str)
        or not ObjectId.is_valid(user_id)
        or not ObjectId.is_valid(session_id)
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid token payload"
        )

    user = await db.users.find_one({
        "_id": ObjectId(user_id)
    })

    if not user or user.get("isBlocked", False):
        raise HTTPException(
            status_code=401,
            detail="User not found or blocked"
        )

    now = datetime.now(timezone.utc)
    token_hash = hash_refresh_token(refresh_token)

    session = await db.sessions.find_one({
        "_id": ObjectId(session_id),
        "userId": ObjectId(user_id),
        "refreshTokenHash": token_hash,
        "revoked": False,
        "expiresAt": {"$gt": now}
    })

    if not session:
        raise HTTPException(
            status_code=401,
            detail="Session is invalid, expired or revoked"
        )

    return user, session, payload


# -----------------------------------------
# REGISTER
# -----------------------------------------

async def register_controller(data: RegisterRequest):

    email = str(data.email).lower()

    user_data = {
        "name": data.name,
        "email": email,
        "password": hash_password(data.password),
        "role": "user",
        "isBlocked": False
    }

    validated_user = UserModel(**user_data)

    try:
        result = await db.users.insert_one(
            validated_user.model_dump()
        )
    except DuplicateKeyError:
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    user = await db.users.find_one({
        "_id": result.inserted_id
    })

    return serialize_auth_user(user)


# -----------------------------------------
# LOGIN
# -----------------------------------------

async def login_controller(data: LoginRequest):

    email = str(data.email).lower()

    user = await db.users.find_one({
        "email": email
    })

    if not user or not verify_password(
        data.password,
        user["password"]
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    if user.get("isBlocked", False):
        raise HTTPException(
            status_code=403,
            detail="Your account has been blocked"
        )

    now = datetime.now(timezone.utc)

    # Generate session ID first
    session_id = ObjectId()

    user_id = str(user["_id"])
    session_id_str = str(session_id)

    # Generate JWTs
    access_token = create_access_token(
        user_id,
        session_id_str
    )

    refresh_token = create_refresh_token(
        user_id,
        session_id_str
    )

    # Save session in MongoDB
    session_data = {
        "_id": session_id,
        "userId": user["_id"],
        "refreshTokenHash": hash_refresh_token(refresh_token),
        "expiresAt": now + timedelta(
            days=REFRESH_TOKEN_EXPIRE_DAYS
        ),
        "revoked": False,
        "createdAt": now,
        "updatedAt": now
    }

    await db.sessions.insert_one(session_data)

    return {
        "user": serialize_auth_user(user),
        "access_token": access_token,
        "refresh_token": refresh_token
    }


# -----------------------------------------
# REFRESH TOKEN
# -----------------------------------------

async def refresh_token_controller(refresh_token: str):

    user, session, payload = await get_active_refresh_session(
        refresh_token
    )

    user_id = str(user["_id"])
    session_id = str(session["_id"])

    now = datetime.now(timezone.utc)

    # Generate new tokens
    new_access_token = create_access_token(
        user_id,
        session_id
    )

    new_refresh_token = create_refresh_token(
        user_id,
        session_id
    )

    new_refresh_hash = hash_refresh_token(new_refresh_token)

    # Atomic refresh-token rotation
    result = await db.sessions.update_one(
        {
            "_id": session["_id"],
            "userId": user["_id"],
            "refreshTokenHash": hash_refresh_token(refresh_token),
            "revoked": False,
            "expiresAt": {"$gt": now}
        },
        {
            "$set": {
                "refreshTokenHash": new_refresh_hash,
                "expiresAt": now + timedelta(
                    days=REFRESH_TOKEN_EXPIRE_DAYS
                ),
                "updatedAt": now
            }
        }
    )

    if result.modified_count != 1:
        raise HTTPException(
            status_code=401,
            detail="Refresh token already used or session invalid"
        )

    return {
        "user": serialize_auth_user(user),
        "access_token": new_access_token,
        "refresh_token": new_refresh_token
    }


# -----------------------------------------
# LOGOUT CURRENT SESSION
# -----------------------------------------

async def logout_controller(refresh_token: str):

    user, session, payload = await get_active_refresh_session(
        refresh_token
    )

    result = await db.sessions.update_one(
        {
            "_id": session["_id"],
            "userId": user["_id"],
            "refreshTokenHash": hash_refresh_token(refresh_token),
            "revoked": False
        },
        {
            "$set": {
                "revoked": True,
                "updatedAt": datetime.now(timezone.utc)
            }
        }
    )

    if result.modified_count != 1:
        raise HTTPException(
            status_code=401,
            detail="Session already revoked"
        )

    return {"message": "Logged out successfully"}


# -----------------------------------------
# LOGOUT ALL SESSIONS
# -----------------------------------------

async def logout_all_controller(refresh_token: str):

    user, session, payload = await get_active_refresh_session(
        refresh_token
    )

    await db.sessions.update_many(
        {
            "userId": user["_id"],
            "revoked": False
        },
        {
            "$set": {
                "revoked": True,
                "updatedAt": datetime.now(timezone.utc)
            }
        }
    )

    return {"message": "Logged out from all devices successfully"}
