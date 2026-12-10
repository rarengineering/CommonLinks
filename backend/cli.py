"""Command line tools for managing admins.

    python -m backend.cli create-admin --username alice
    python -m backend.cli set-password --username alice
    python -m backend.cli list-admins
    python -m backend.cli delete-admin --username alice

Passwords are asked interactively. For automation (e.g. E2E tests) the password
can be passed in the environment variable ADMIN_PASSWORD instead.

On the production server use the wrapper `sudo commonlinks-cli …`, which loads
the production configuration and runs as the service user.
"""

import argparse
import getpass
import os
import sys

from sqlalchemy import Engine
from sqlmodel import Session, col, select

from backend.core.config import Settings
from backend.core.database import create_db_engine, find_user, init_db
from backend.core.security import BCRYPT_MAX_PASSWORD_BYTES, hash_password
from models.user import User

MIN_PASSWORD_LENGTH = 12


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m backend.cli")
    commands = parser.add_subparsers(dest="command", required=True)

    create = commands.add_parser("create-admin", help="Admin-Benutzer anlegen")
    create.add_argument("--username", required=True)

    set_password = commands.add_parser("set-password", help="Passwort eines Admins neu setzen")
    set_password.add_argument("--username", required=True)

    commands.add_parser("list-admins", help="Alle Admins auflisten")

    delete = commands.add_parser("delete-admin", help="Admin-Benutzer löschen")
    delete.add_argument("--username", required=True)

    args = parser.parse_args(argv)
    engine = _open_database()

    if args.command == "create-admin":
        return create_admin(engine, args.username)
    if args.command == "set-password":
        return set_admin_password(engine, args.username)
    if args.command == "list-admins":
        return list_admins(engine)
    if args.command == "delete-admin":
        return delete_admin(engine, args.username)
    return 1


def create_admin(engine: Engine, username: str) -> int:
    with Session(engine) as session:
        if find_user(session, username):
            return _error(f"Benutzer '{username}' existiert bereits")

        password = _read_new_password()
        if password is None:
            return 1
        session.add(User(username=username, password_hash=_hash(password)))
        session.commit()

    print(f"Admin '{username}' angelegt.")
    return 0


def set_admin_password(engine: Engine, username: str) -> int:
    with Session(engine) as session:
        user = find_user(session, username)
        if user is None:
            return _error(f"Benutzer '{username}' existiert nicht")

        password = _read_new_password()
        if password is None:
            return 1
        user.password_hash = _hash(password)
        session.add(user)
        session.commit()

    # Existing sessions stay valid until their token expires (JWT_EXPIRE_MINUTES).
    print(f"Passwort für '{username}' geändert.")
    return 0


def list_admins(engine: Engine) -> int:
    with Session(engine) as session:
        users = session.exec(select(User).order_by(col(User.username))).all()

    if not users:
        print("Keine Admins vorhanden.")
    for user in users:
        print(f"{user.username}\t(angelegt {user.created_at:%Y-%m-%d %H:%M})")
    return 0


def delete_admin(engine: Engine, username: str) -> int:
    with Session(engine) as session:
        user = find_user(session, username)
        if user is None:
            return _error(f"Benutzer '{username}' existiert nicht")
        session.delete(user)
        session.commit()

    print(f"Admin '{username}' gelöscht.")
    return 0


def _open_database() -> Engine:
    settings = Settings()  # values come from env / .env
    engine = create_db_engine(settings)
    init_db(engine)
    return engine


def _hash(password: str) -> str:
    return hash_password(password, Settings().bcrypt_rounds)


def _read_new_password() -> str | None:
    """Ask for a new password (or take ADMIN_PASSWORD). Returns None if it is invalid."""
    password = os.environ.get("ADMIN_PASSWORD")
    if password is None:
        try:
            password = getpass.getpass("Passwort: ")
            repeated = getpass.getpass("Passwort wiederholen: ")
        except (EOFError, KeyboardInterrupt):
            # No terminal (e.g. in a script) or Ctrl+C: no traceback, just a message.
            _error("Kein Passwort eingegeben (abgebrochen oder kein Terminal)")
            return None
        if password != repeated:
            _error("Passwörter stimmen nicht überein")
            return None

    if len(password) < MIN_PASSWORD_LENGTH:
        _error(f"Passwort muss mindestens {MIN_PASSWORD_LENGTH} Zeichen lang sein")
        return None
    if len(password.encode()) > BCRYPT_MAX_PASSWORD_BYTES:
        _error(f"Passwort darf höchstens {BCRYPT_MAX_PASSWORD_BYTES} Bytes lang sein")
        return None
    return password


def _error(message: str) -> int:
    print(f"Fehler: {message}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
