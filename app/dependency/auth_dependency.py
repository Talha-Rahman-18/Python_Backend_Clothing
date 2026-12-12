from datetime import datetime, timezone

import jwt
from bson import ObjectId
from fastapi import Cookie, Depends, HTTPException, status,Header

from app.db import db
from app.utils.token_utils import verify_token


async def get_current_user(
    access_token: str | None = Cookie(default=None)
    
) -> dict:

    # 1. Check whether the access token cookie exists
    if not access_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required"
        )

    # 2. Decode and verify the JWT
    try:
        payload = verify_token(access_token)
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token"
        )

    # 3. Ensure this is an access token, not a refresh token
    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid access token"
        )

    # 4. Validate user ID and session ID
    user_id = payload.get("sub")
    session_id = payload.get("sid")

    if (
        not isinstance(user_id, str)
        or not isinstance(session_id, str)
        or not ObjectId.is_valid(user_id)
        or not ObjectId.is_valid(session_id)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload"
        )

    user_object_id = ObjectId(user_id)
    session_object_id = ObjectId(session_id)

    # 5. Check whether this session is still active
    now = datetime.now(timezone.utc)

    session = await db.sessions.find_one({
        "_id": session_object_id,
        "userId": user_object_id,
        "revoked": False,
        "expiresAt": {"$gt": now}
    })

    if not session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or revoked. Please log in again."
        )

    # 6. Fetch the authenticated user
    user = await db.users.find_one({
        "_id": user_object_id
    })

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found"
        )

    # 7. Reject blocked users
    if user.get("isBlocked", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been blocked"
        )

    # Don't expose the password hash to route handlers accidentally
    user.pop("password", None)

    # This is our equivalent of req.user
    return user


async def get_admin_user(
    current_user: dict = Depends(get_current_user)
) -> dict:

    if current_user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )

    return current_user