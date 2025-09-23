"""Database engine and session helpers."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Callable, Iterator

from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker
from sqlmodel import Session, SQLModel, create_engine

from ..config import Settings
from . import models  # noqa: F401 - ensure models are registered with metadata


class ForgeSessionManager:
    """Thin wrapper around SQLModel sessions for the orchestrator."""

    def __init__(self, engine: Engine) -> None:
        self.engine = engine
        self._session_factory = sessionmaker(
            bind=self.engine,
            class_=Session,
            expire_on_commit=False,
        )

    @contextmanager
    def session(self) -> Iterator[Session]:
        session = self._session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()


def create_engine_from_settings(settings: Settings) -> Engine:
    """Construct a SQLAlchemy engine using application settings."""

    database_url = settings.database_url
    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
    return create_engine(database_url, echo=settings.sql_echo, connect_args=connect_args)


def init_db(engine: Engine) -> None:
    """Create database tables if they do not already exist."""

    SQLModel.metadata.create_all(engine)


def provide_session(manager: ForgeSessionManager) -> Callable[[], Iterator[Session]]:
    """Produce a FastAPI dependency that yields a SQLModel session."""

    def _dependency() -> Iterator[Session]:
        with manager.session() as session:
            yield session

    return _dependency


# Default session dependency for monitoring routes
def get_session() -> Iterator[Session]:
    """FastAPI dependency to get a database session."""
    from ..app import session_manager  # Import here to avoid circular imports
    with session_manager.session() as session:
        yield session