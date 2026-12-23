"""Thin async FastAPI router for the ``chatbot`` module."""

from uuid import UUID

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.chatbot.application.commands import (
    DeleteChatSessionCommandHandler,
    SendChatMessageCommandHandler,
)
from app.chatbot.application.queries import (
    GetQuickPromptsQueryHandler,
    GetSessionMessagesQueryHandler,
    ListChatSessionsQueryHandler,
)
from app.chatbot.contracts import ChatSessionSummaryDto
from app.chatbot.schemas import (
    ChatMessageDto,
    QuickPromptItem,
    SendChatRequest,
)
from app.core.deps import CurrentUser
from app.shared.application.response import ApiResponse
from app.shared.domain.exceptions import EntityNotFoundError

router = APIRouter(prefix="/chatbot", tags=["chatbot"])


@router.post("/chat")
@inject
async def chat_stream(
    request: SendChatRequest,
    handler: FromDishka[SendChatMessageCommandHandler],
    current_user: CurrentUser,
) -> StreamingResponse:
    generator = handler.execute(
        message=request.message,
        session_id=request.session_id,
        actor=current_user,
    )
    return StreamingResponse(
        generator,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/sessions", response_model=ApiResponse[list[ChatSessionSummaryDto]])
@inject
async def get_sessions(
    handler: FromDishka[ListChatSessionsQueryHandler],
    current_user: CurrentUser,
):
    sessions = await handler.execute(current_user)
    return ApiResponse.success(data=sessions)


@router.get(
    "/sessions/{session_id}/messages",
    response_model=ApiResponse[list[ChatMessageDto]],
)
@inject
async def get_session_messages(
    session_id: UUID,
    handler: FromDishka[GetSessionMessagesQueryHandler],
    current_user: CurrentUser,
):
    messages = await handler.execute(session_id, current_user)
    return ApiResponse.success(data=messages)


@router.delete("/sessions/{session_id}", response_model=ApiResponse[bool])
@inject
async def delete_session(
    session_id: UUID,
    handler: FromDishka[DeleteChatSessionCommandHandler],
    current_user: CurrentUser,
):
    success = await handler.execute(session_id, current_user)
    if not success:
        raise EntityNotFoundError(
            "Phiên trò chuyện không tồn tại hoặc không thuộc quyền sở hữu",
            details={"session_id": str(session_id)},
        )
    return ApiResponse.success(data=True, message="Đã xóa phiên trò chuyện")


@router.get("/quick-prompts", response_model=ApiResponse[list[QuickPromptItem]])
@inject
async def get_quick_prompts(
    handler: FromDishka[GetQuickPromptsQueryHandler],
    current_user: CurrentUser,
):
    prompts = await handler.execute(current_user)
    return ApiResponse.success(data=prompts)


__all__ = ["router"]
