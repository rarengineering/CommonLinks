from datetime import UTC, datetime

from pydantic import BaseModel
from pydantic import Field as PydanticField
from sqlmodel import Field, SQLModel


def _utc_now() -> datetime:
    return datetime.now(UTC)


class User(SQLModel, table=True):
    """An administrator who may create, edit and delete links."""

    __tablename__ = "users"

    id: int | None = Field(default=None, primary_key=True)
    username: str = Field(unique=True, index=True, max_length=50)
    password_hash: str
    created_at: datetime = Field(default_factory=_utc_now)


class UserRead(BaseModel):
    """What the API reveals about a user."""

    username: str


class LoginRequest(BaseModel):
    username: str = PydanticField(min_length=1, max_length=50)
    password: str = PydanticField(min_length=1, max_length=128)
