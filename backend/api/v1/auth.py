import logging

from fastapi import APIRouter, HTTPException, Response, status

from backend.api.deps import AdminDep, SessionDep, SettingsDep
from backend.core.database import find_user
from backend.core.security import (
    ACCESS_TOKEN_COOKIE,
    DUMMY_PASSWORD_HASH,
    create_access_token,
    verify_password,
)
from models.user import LoginRequest, UserRead

router = APIRouter(prefix="/auth", tags=["auth"])
audit_log = logging.getLogger("commonlinks.audit")

# The cookie is only sent to the API, never readable by JavaScript.
COOKIE_PATH = "/api"


@router.post("/login")
def login(
    credentials: LoginRequest, response: Response, session: SessionDep, settings: SettingsDep
) -> UserRead:
    user = find_user(session, credentials.username)
    # Always run bcrypt, even for unknown users, so response times reveal nothing.
    password_hash = user.password_hash if user else DUMMY_PASSWORD_HASH
    password_ok = verify_password(credentials.password, password_hash)

    if user is None or not password_ok:
        audit_log.warning("login failed username=%r", credentials.username)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Benutzername oder Passwort falsch",
        )

    token = create_access_token(
        user.username, settings.jwt_secret.get_secret_value(), settings.jwt_expire_minutes
    )
    response.set_cookie(
        key=ACCESS_TOKEN_COOKIE,
        value=token,
        max_age=settings.jwt_expire_minutes * 60,
        path=COOKIE_PATH,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
    )
    audit_log.info("login username=%r", user.username)
    return UserRead(username=user.username)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response, settings: SettingsDep) -> None:
    # No login required: logging out with an expired token must still work.
    response.delete_cookie(
        key=ACCESS_TOKEN_COOKIE,
        path=COOKIE_PATH,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
    )


@router.get("/me")
def me(admin: AdminDep) -> UserRead:
    return UserRead(username=admin.username)
