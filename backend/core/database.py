from sqlalchemy import Engine
from sqlmodel import Session, SQLModel, col, create_engine, select

from backend.core.config import Settings
from models.user import User


def create_db_engine(settings: Settings) -> Engine:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    return create_engine(
        f"sqlite:///{settings.database_file}",
        # FastAPI runs sync endpoints in a thread pool.
        connect_args={"check_same_thread": False},
    )


def init_db(engine: Engine) -> None:
    """Create missing tables. No migrations yet: the schema only holds users."""
    SQLModel.metadata.create_all(engine)


def find_user(session: Session, username: str) -> User | None:
    return session.exec(select(User).where(col(User.username) == username)).first()
