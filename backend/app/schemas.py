import datetime

from pydantic import BaseModel, Field

ALLOWED_MODELS = {"deepseek-flash", "deepseek-v4-pro"}


class RegisterIn(BaseModel):
    username: str = Field(min_length=2, max_length=50)
    password: str = Field(min_length=6, max_length=200)


class LoginIn(BaseModel):
    username: str
    password: str


class UserOut(BaseModel):
    id: int
    username: str


class TokenOut(BaseModel):
    token: str
    user: UserOut


class ConversationIn(BaseModel):
    title: str | None = Field(default=None, max_length=255)


class ConversationPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    model: str | None = None


class ConversationOut(BaseModel):
    id: int
    title: str
    model: str
    created_at: datetime.datetime
    updated_at: datetime.datetime


class MessageOut(BaseModel):
    id: int
    role: str
    content: str
    reasoning: str | None
    sources: list[dict] | None = None
    created_at: datetime.datetime


class ChatIn(BaseModel):
    content: str = Field(min_length=1)
    thinking: bool = False
    web_search: bool = False
    model: str | None = None
