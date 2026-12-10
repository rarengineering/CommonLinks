"""FastAPI dependencies shared by all routes.

Shared objects (settings, engine, stores) live on `app.state`; they are created
once in `backend.main.create_app`.
"""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlmodel import Session

from backend.core.config import Settings
from backend.core.database import find_user
from backend.core.link_store import LinkStore
from backend.core.logo_storage import LogoStorage
from backend.core.security import ACCESS_TOKEN_COOKIE, InvalidTokenError, decode_access_token
from models.user import User


def get_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_session(request: Request) -> Iterator[Session]:
    with Session(request.app.state.engine) as session:
        yield session


def get_link_store(request: Request) -> LinkStore:
    store: LinkStore = request.app.state.link_store
    return store


def get_logo_storage(request: Request) -> LogoStorage:
    storage: LogoStorage = request.app.state.logo_storage
    return storage


SettingsDep = Annotated[Settings, Depends(get_settings)]
SessionDep = Annotated[Session, Depends(get_session)]
LinkStoreDep = Annotated[LinkStore, Depends(get_link_store)]
LogoStorageDep = Annotated[LogoStorage, Depends(get_logo_storage)]


def get_current_admin(request: Request, session: SessionDep, settings: SettingsDep) -> User:
    not_authenticated = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED, detail="Nicht angemeldet"
    )
    token = request.cookies.get(ACCESS_TOKEN_COOKIE)
    if not token:
        raise not_authenticated
    try:
        username = decode_access_token(token, settings.jwt_secret.get_secret_value())
    except InvalidTokenError:
        raise not_authenticated from None

    user = find_user(session, username)
    if user is None:
        raise not_authenticated
    return user


AdminDep = Annotated[User, Depends(get_current_admin)]
