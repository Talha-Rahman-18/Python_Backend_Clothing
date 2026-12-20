
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from bson import ObjectId

from app.agent.conversation_service import (
    create_conversation,
    get_conversation,
)
from app.db import db
from app.dependency.auth_dependency import get_current_user


router = APIRouter(
    prefix="/agent/conversations",
    tags=["Agent Conversations"]
)


def get_user_id(current_user):
    """
    Adjust this according to your get_current_user return type.
    """
    if isinstance(current_user, dict):
        return str(current_user.get("_id") or current_user.get("id"))

    return str(
        getattr(current_user, "id", None)
        or getattr(current_user, "_id", None)
    )


def format_messages(contents: list) -> list:
    """
    Convert Gemini conversation contents into frontend messages.
    Keep original contents in MongoDB for Gemini conversation history.
    """

    messages = []

    for index, item in enumerate(contents):

        role = item.get("role")
        parts = item.get("parts", [])

        # Gemini uses "model" for assistant messages
        if role == "model":
            role = "assistant"

        if role not in ["user", "assistant"]:
            continue

        # Extract text parts only
        text_parts = [
            part.get("text")
            for part in parts
            if isinstance(part, dict) and part.get("text")
        ]

        if not text_parts:
            continue

        messages.append({
            "id": str(index),
            "role": role,
            "content": "\n".join(text_parts),
            "ui": None
        })

    return messages


# ----------------------------------
# GET ALL USER CONVERSATIONS
# ----------------------------------

@router.get("/")
async def get_all_conversations(
    current_user=Depends(get_current_user)
):

    user_id = get_user_id(current_user)

    if not ObjectId.is_valid(user_id):
        raise HTTPException(
            status_code=401,
            detail="Invalid user"
        )

    cursor = db.conversations.find(
        {"userId": ObjectId(user_id)},
        {
            "title": 1,
            "createdAt": 1,
            "updatedAt": 1
        }
    ).sort("updatedAt", -1)

    conversations = []

    async for conversation in cursor:
        conversations.append({
            "conversation_id": str(conversation["_id"]),
            "title": conversation.get("title", "New conversation"),
            "created_at": conversation.get("createdAt"),
            "updated_at": conversation.get("updatedAt")
        })

    return {
        "conversations": conversations
    }


# ----------------------------------
# GET SINGLE CONVERSATION
# ----------------------------------

@router.get("/{conversation_id}")
async def get_single_conversation(
    conversation_id: str,
    current_user=Depends(get_current_user)
):

    user_id = get_user_id(current_user)

    conversation = await get_conversation(
        conversation_id=conversation_id,
        user_id=user_id
    )

    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found"
        )

    return {
        "conversation_id": str(conversation["_id"]),
        "title": conversation.get("title", "New conversation"),
        "messages": format_messages(
            conversation.get("contents", [])
        )
    }


# ----------------------------------
# CREATE NEW CONVERSATION
# ----------------------------------

@router.post("", status_code=status.HTTP_201_CREATED)
async def create_new_conversation(
    current_user=Depends(get_current_user)
):

    user_id = get_user_id(current_user)

    if not ObjectId.is_valid(user_id):
        raise HTTPException(
            status_code=401,
            detail="Invalid user"
        )

    conversation = await create_conversation(user_id)

    return {
        "conversation_id": str(conversation["_id"]),
        "title": conversation["title"],
        "message": "Conversation created successfully"
    }
