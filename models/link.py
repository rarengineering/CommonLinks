from datetime import datetime
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator

ALLOWED_URL_SCHEMES = ("http", "https")


class LinkBase(BaseModel):
    """Fields an admin can edit."""

    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=100)
    url: str = Field(min_length=1, max_length=2048)
    description: str | None = Field(default=None, max_length=300)
    category: str | None = Field(default=None, max_length=50)

    @field_validator("url")
    @classmethod
    def url_must_be_http(cls, value: str) -> str:
        parts = urlsplit(value)
        if parts.scheme.lower() not in ALLOWED_URL_SCHEMES or not parts.netloc:
            raise ValueError("URL muss mit http:// oder https:// beginnen")
        return value

    @field_validator("description", "category")
    @classmethod
    def empty_string_to_none(cls, value: str | None) -> str | None:
        return value or None


class LinkCreate(LinkBase):
    pass


class LinkUpdate(LinkBase):
    position: int = Field(ge=0)


class Link(LinkBase):
    """A link as stored in links.json and returned by the API."""

    id: str
    logo: str | None = None
    position: int = Field(ge=0)
    updated_at: datetime
