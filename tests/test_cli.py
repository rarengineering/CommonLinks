from pathlib import Path

import pytest
from sqlmodel import Session

from backend.cli import main
from backend.core.config import Settings
from backend.core.database import create_db_engine, find_user
from backend.core.security import verify_password

PASSWORD = "a-long-enough-password"


@pytest.fixture(autouse=True)
def cli_environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The CLI reads its settings from the environment; point it to a temp directory."""
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("JWT_SECRET", "cli-test-secret-that-is-at-least-32-bytes")
    monkeypatch.setenv("BCRYPT_ROUNDS", "4")
    monkeypatch.setenv("ADMIN_PASSWORD", PASSWORD)


def password_hash_of(username: str) -> str | None:
    engine = create_db_engine(Settings())
    with Session(engine) as session:
        user = find_user(session, username)
        return user.password_hash if user else None


def test_create_admin() -> None:
    assert main(["create-admin", "--username", "alice"]) == 0

    password_hash = password_hash_of("alice")
    assert password_hash is not None
    assert verify_password(PASSWORD, password_hash)


def test_create_admin_twice_fails() -> None:
    main(["create-admin", "--username", "alice"])

    assert main(["create-admin", "--username", "alice"]) == 1


def test_create_admin_rejects_short_password(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ADMIN_PASSWORD", "short")

    assert main(["create-admin", "--username", "alice"]) == 1
    assert password_hash_of("alice") is None


def test_create_admin_without_terminal_fails_cleanly(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ADMIN_PASSWORD")

    def no_terminal(prompt: str = "") -> str:
        raise EOFError

    monkeypatch.setattr("getpass.getpass", no_terminal)

    assert main(["create-admin", "--username", "alice"]) == 1
    assert password_hash_of("alice") is None


def test_set_password(monkeypatch: pytest.MonkeyPatch) -> None:
    main(["create-admin", "--username", "alice"])
    monkeypatch.setenv("ADMIN_PASSWORD", "another-long-password")

    assert main(["set-password", "--username", "alice"]) == 0

    password_hash = password_hash_of("alice")
    assert password_hash is not None
    assert verify_password("another-long-password", password_hash)
    assert not verify_password(PASSWORD, password_hash)


def test_set_password_for_unknown_user_fails() -> None:
    assert main(["set-password", "--username", "nobody"]) == 1


def test_list_admins(capsys: pytest.CaptureFixture[str]) -> None:
    main(["create-admin", "--username", "bob"])
    main(["create-admin", "--username", "alice"])
    capsys.readouterr()

    assert main(["list-admins"]) == 0

    lines = capsys.readouterr().out.splitlines()
    assert [line.split("\t")[0] for line in lines] == ["alice", "bob"]


def test_delete_admin() -> None:
    main(["create-admin", "--username", "alice"])

    assert main(["delete-admin", "--username", "alice"]) == 0
    assert password_hash_of("alice") is None


def test_delete_unknown_admin_fails() -> None:
    assert main(["delete-admin", "--username", "nobody"]) == 1
