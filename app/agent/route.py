
from fastapi import APIRouter, Depends, HTTPException

from app.dependency.auth_dependency import get_current_user
from app.agent.service import generate_response
from app.agent.conversation_service import (
    create_conversation,
    get_conversation
)
from app.agent.schema import ChatRequest, ChatResponse

router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
async def chat(
    data: ChatRequest,
    current_user: dict = Depends(get_current_user)
):
    user_id = str(current_user["_id"])

    if data.conversation_id:
        conversation = await get_conversation(
            data.conversation_id,
            user_id
        )

        if not conversation:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found"
            )
    else:
        conversation = await create_conversation(
            user_id=user_id,
            first_message=data.message
        )

    conversation_id = str(conversation["_id"])

    result = await generate_response(
        message=data.message,
        user_id=user_id,
        conversation_id=conversation_id
    )

    return ChatResponse(
        reply=result["reply"],
        ui=result["ui"],
        conversation_id=conversation_id
    )
