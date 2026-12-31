"""Route for sending a customer message and getting the assistant's turn."""

from app.dependencies import getChatService
from app.schemas.chat import ChatRequest, ChatTurn
from app.services.chat_service import ChatService
from fastapi import APIRouter, Depends

router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=ChatTurn)
async def postChat(
    request: ChatRequest, service: ChatService = Depends(getChatService)
) -> ChatTurn:
    """Send one customer message and return the assistant's turn."""
    return await service.handleMessage(request)
