import datetime

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.dialects.mysql import DATETIME
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


def utcnow() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(
        DATETIME(fsp=6), default=utcnow
    )


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False, default="新会话")
    model: Mapped[str] = mapped_column(String(50), nullable=False, default="deepseek-flash")
    created_at: Mapped[datetime.datetime] = mapped_column(
        DATETIME(fsp=6), default=utcnow
    )
    # Activity clock: bumped by chat only, so recency ordering survives same-second
    # ties and renaming does not jump an old conversation to the top.
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DATETIME(fsp=6), default=utcnow, index=True
    )


# SQLAlchemy's MySQL dialect picks TEXT/TINYTEXT/MEDIUMTEXT/LONGTEXT by length.
LONGTEXT_LEN = 2**32 - 1


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(10), nullable=False)
    content: Mapped[str] = mapped_column(
        Text(length=LONGTEXT_LEN), nullable=False, default=""
    )
    reasoning: Mapped[str | None] = mapped_column(
        Text(length=LONGTEXT_LEN), nullable=True
    )
    # JSON list of {"url", "title"} from web search; NULL when search was off.
    sources: Mapped[str | None] = mapped_column(
        Text(length=LONGTEXT_LEN), nullable=True
    )
    created_at: Mapped[datetime.datetime] = mapped_column(
        DATETIME(fsp=6), default=utcnow
    )
