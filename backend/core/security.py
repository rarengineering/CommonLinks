from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

ACCESS_TOKEN_COOKIE = "access_token"  # noqa: S105  (cookie name, not a secret)
JWT_ALGORITHM = "HS256"

# bcrypt only looks at the first 72 bytes of a password.
BCRYPT_MAX_PASSWORD_BYTES = 72

# Hash of a random, unknown password. Checked when a username does not exist,
# so that a failed login takes the same time whether or not the user exists.
DUMMY_PASSWORD_HASH = "$2b$12$ogMMxlOu0/kB3vLe8xYVquLgfGkFfq/g.LVCAYJKPRG3VAedaoDsm"  # noqa: S105


class InvalidTokenError(Exception):
    """The access token is missing, expired, malformed or has a wrong signature."""


def hash_password(password: str, rounds: int = 12) -> str:
    password_bytes = password.encode()
    if len(password_bytes) > BCRYPT_MAX_PASSWORD_BYTES:
        raise ValueError(f"Passwort darf höchstens {BCRYPT_MAX_PASSWORD_BYTES} Bytes lang sein")
    return bcrypt.hashpw(password_bytes, bcrypt.gensalt(rounds)).decode()


def verify_password(password: str, password_hash: str) -> bool:
    password_bytes = password.encode()
    if len(password_bytes) > BCRYPT_MAX_PASSWORD_BYTES:
        return False
    return bcrypt.checkpw(password_bytes, password_hash.encode())


def create_access_token(username: str, secret: str, expire_minutes: int) -> str:
    now = datetime.now(UTC)
    payload = {"sub": username, "iat": now, "exp": now + timedelta(minutes=expire_minutes)}
    return jwt.encode(payload, secret, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str, secret: str) -> str:
    """Return the username stored in a valid token."""
    try:
        payload = jwt.decode(
            token, secret, algorithms=[JWT_ALGORITHM], options={"require": ["exp", "sub"]}
        )
    except jwt.PyJWTError as error:
        raise InvalidTokenError(str(error)) from error

    username = payload["sub"]
    if not isinstance(username, str):
        raise InvalidTokenError("Subject is not a string")
    return username
