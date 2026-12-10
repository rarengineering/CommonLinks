import pytest

from backend.core.security import (
    DUMMY_PASSWORD_HASH,
    InvalidTokenError,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)

SECRET = "unit-test-secret-that-is-at-least-32-bytes"


def test_password_hash_roundtrip() -> None:
    password_hash = hash_password("s3cret-password", rounds=4)

    assert password_hash != "s3cret-password"
    assert verify_password("s3cret-password", password_hash)
    assert not verify_password("other-password", password_hash)


def test_too_long_password_cannot_be_hashed() -> None:
    with pytest.raises(ValueError):
        hash_password("x" * 73, rounds=4)


def test_too_long_password_never_verifies() -> None:
    password_hash = hash_password("x" * 72, rounds=4)

    assert not verify_password("x" * 73, password_hash)


def test_dummy_hash_is_a_valid_bcrypt_hash() -> None:
    assert not verify_password("anything", DUMMY_PASSWORD_HASH)


def test_token_roundtrip() -> None:
    token = create_access_token("alice", SECRET, expire_minutes=5)

    assert decode_access_token(token, SECRET) == "alice"


def test_token_with_other_secret_is_invalid() -> None:
    token = create_access_token("alice", SECRET, expire_minutes=5)

    with pytest.raises(InvalidTokenError):
        decode_access_token(token, "another-secret-that-is-at-least-32-bytes")


def test_garbage_token_is_invalid() -> None:
    with pytest.raises(InvalidTokenError):
        decode_access_token("not-a-jwt", SECRET)
