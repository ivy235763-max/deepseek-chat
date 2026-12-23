import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_db
from ..deps import get_current_user
from ..models import Conversation, Message, User
from ..schemas import (
    ALLOWED_MODELS,
    ConversationIn,
    ConversationOut,
    ConversationPatch,
    MessageOut,
)

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


async def get_owned(
    conv_id: int, user: User, db: AsyncSession
) -> Conversation:
    conv = await db.scalar(
        select(Conversation).where(
            Conversation.id == conv_id, Conversation.user_id == user.id
        )
    )
    if conv is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    return conv


@router.get("", response_model=list[ConversationOut])
async def list_conversations(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    rows = await db.scalars(
        select(Conversation)
        .where(Conversation.user_id == user.id)
        .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
    )
    return list(rows)


@router.post("", response_model=ConversationOut)
async def create_conversation(
    body: ConversationIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conv = Conversation(
        user_id=user.id, title=body.title or "新会话", model="deepseek-flash"
    )
    db.add(conv)
    await db.commit()
    await db.refresh(conv)
    return conv


@router.patch("/{conv_id}", response_model=ConversationOut)
async def patch_conversation(
    conv_id: int,
    body: ConversationPatch,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if body.model is not None and body.model not in ALLOWED_MODELS:
        raise HTTPException(status_code=422, detail="不支持的模型")
    conv = await get_owned(conv_id, user, db)
    if body.title is not None:
        conv.title = body.title
    if body.model is not None:
        conv.model = body.model
    await db.commit()
    await db.refresh(conv)
    return conv


@router.delete("/{conv_id}", status_code=204)
async def delete_conversation(
    conv_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conv = await get_owned(conv_id, user, db)
    # Explicit cascade: SQLite (tests) does not honour ON DELETE CASCADE here.
    await db.execute(delete(Message).where(Message.conversation_id == conv.id))
    await db.delete(conv)
    await db.commit()
    return None


@router.get("/{conv_id}/messages", response_model=list[MessageOut])
async def list_messages(
    conv_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await get_owned(conv_id, user, db)
    rows = await db.scalars(
        select(Message)
        .where(Message.conversation_id == conv_id)
        .order_by(Message.id.asc())
    )
    return [_message_out(m) for m in rows]


def _message_out(m: Message) -> MessageOut:
    sources = None
    if m.sources:
        try:
            sources = json.loads(m.sources)
        except json.JSONDecodeError:
            sources = None
    return MessageOut(
        id=m.id,
        role=m.role,
        content=m.content,
        reasoning=m.reasoning,
        sources=sources,
        created_at=m.created_at,
    )
