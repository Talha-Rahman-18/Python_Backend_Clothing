
from datetime import datetime, timezone

from bson import ObjectId

from app.db import db

def generate_conversation_title(message: str) -> str:
    words = message.strip().split()

    if len(words) > 5:
        return " ".join(words[:5]) + "..."

    return " ".join(words) or "New conversation"

async def create_conversation(
    user_id: str,
    first_message: str
) -> dict:

    now = datetime.now(timezone.utc)

    conversation = {
        "userId": ObjectId(user_id),
        "title": generate_conversation_title(first_message),
        "summary": "",
        "summaryThrough": 0,
        "contents": [],
        "createdAt": now,
        "updatedAt": now,
    }

    result = await db.conversations.insert_one(conversation)
    conversation["_id"] = result.inserted_id

    return conversation


async def get_conversation(
    conversation_id: str,
    user_id: str
) -> dict | None:

    if not ObjectId.is_valid(conversation_id):
        return None

    if not ObjectId.is_valid(user_id):
        return None

    return await db.conversations.find_one({
        "_id": ObjectId(conversation_id),
        "userId": ObjectId(user_id)
    })


async def save_conversation_messages(
    conversation_id: str,
    user_id: str,
    messages: list[dict]
) -> None:

    if not ObjectId.is_valid(conversation_id):
        raise ValueError("Invalid conversation ID")

    if not ObjectId.is_valid(user_id):
        raise ValueError("Invalid user ID")

    if not messages:
        return

    await db.conversations.update_one(
        {
            "_id": ObjectId(conversation_id),
            "userId": ObjectId(user_id)
        },
        {
            "$push": {
                "contents": {
                    "$each": messages
                }
            },
            "$set": {
                "updatedAt": datetime.now(timezone.utc)
            }
        }
    )


async def update_conversation_summary(
    conversation_id: str,
    user_id: str,
    summary: str,
    summary_through: int
) -> None:

    await db.conversations.update_one(
        {
            "_id": ObjectId(conversation_id),
            "userId": ObjectId(user_id)
        },
        {
            "$set": {
                "summary": summary,
                "summaryThrough": summary_through,
                "updatedAt": datetime.now(timezone.utc)
            }
        }
    )
