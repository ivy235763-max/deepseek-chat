import asyncio
import json
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from ..db import get_db, get_session_factory
from ..deps import get_current_user
from ..models import Conversation, Message, User, utcnow
from ..schemas import ALLOWED_MODELS, ChatIn
from ..sse import sse_event
from .. import deepseek

router = APIRouter(prefix="/api/conversations", tags=["chat"])

SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}


async def _load_owned(conv_id: int, user_id: int, db: AsyncSession) -> Conversation:
    conv = await db.scalar(
        select(Conversation).where(
            Conversation.id == conv_id, Conversation.user_id == user_id
        )
    )
    if conv is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    return conv


@router.post("/{conv_id}/chat")
async def chat(
    conv_id: int,
    body: ChatIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    session_factory: async_sessionmaker[AsyncSession] = Depends(get_session_factory),
):
    conv = await _load_owned(conv_id, user.id, db)
    model = body.model or conv.model
    if model not in ALLOWED_MODELS:
        raise HTTPException(status_code=422, detail="不支持的模型")

    history = list(
        await db.scalars(
            select(Message)
            .where(Message.conversation_id == conv_id)
            .order_by(Message.id.asc())
        )
    )
    messages = [{"role": m.role, "content": m.content} for m in history if m.role in ("user", "assistant")]
    messages.append({"role": "user", "content": body.content})

    # Persist the user's message up front so history survives a dropped stream.
    db.add(Message(conversation_id=conv_id, role="user", content=body.content))
    if model != conv.model:
        conv.model = model
    await db.commit()

    payload = deepseek.build_payload(messages, model, body.thinking, body.web_search)

    async def event_stream() -> AsyncIterator[str]:
        content = ""
        reasoning = ""
        sources: list[dict] = []
        failed = False

        async def persist() -> Message:
            async with session_factory() as save_db:
                saved = Message(
                    conversation_id=conv_id,
                    role="assistant",
                    content=content,
                    reasoning=reasoning or None,
                    sources=json.dumps(sources, ensure_ascii=False) if sources else None,
                )
                save_db.add(saved)
                await save_db.execute(
                    update(Conversation)
                    .where(Conversation.id == conv_id)
                    .values(updated_at=utcnow())
                )
                await save_db.commit()
                await save_db.refresh(saved)
                return saved

        try:
            async for event, data in deepseek.map_events(deepseek.stream_upstream(payload)):
                if event == "content":
                    content += data.get("delta", "")
                elif event == "reasoning":
                    reasoning += data.get("delta", "")
                elif event == "search" and data.get("sources"):
                    sources = data["sources"]
                yield sse_event(event, data)
        except Exception as exc:  # upstream failure
            failed = True
            yield sse_event("error", {"message": f"上游服务异常：{type(exc).__name__}"})
        finally:
            # Runs on success, upstream error and client disconnect (CancellationError).
            # Shielded so a cancellation cannot abort the write itself.
            saved = None
            if content or reasoning or sources:
                try:
                    saved = await asyncio.shield(persist())
                except BaseException:
                    saved = None

        if saved is not None and not failed:
            yield sse_event("done", {"message_id": saved.id, "conversation_id": conv_id})

    return StreamingResponse(event_stream(), media_type="text/event-stream", headers=SSE_HEADERS)
