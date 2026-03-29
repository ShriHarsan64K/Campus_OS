from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from contextlib import contextmanager
from pathlib import Path
from app.config import settings


def _resolve_database_url(url: str) -> str:
    """
    If using SQLite with a relative path, anchor it to the backend/ directory
    so the .db file is always created in backend/ regardless of where the
    script is run from.
    """
    if url.startswith("sqlite:///") and not url.startswith("sqlite:////"):
        relative = url.replace("sqlite:///", "")
        # app/core/database.py → go up 3 levels to reach backend/
        backend_dir = Path(__file__).resolve().parent.parent.parent
        absolute = backend_dir / relative.lstrip("./")
        return f"sqlite:///{absolute}"
    return url


class Database:
    """Database connection manager"""

    def __init__(self):
        resolved_url = _resolve_database_url(settings.DATABASE_URL)

        is_sqlite = resolved_url.startswith("sqlite")
        connect_args = {"check_same_thread": False} if is_sqlite else {}

        self.engine = create_engine(
            resolved_url,
            connect_args=connect_args
        )
        self.SessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=self.engine
        )

    @contextmanager
    def get_session(self) -> Session:
        """Context manager for database sessions"""
        session = self.SessionLocal()
        try:
            yield session
            session.commit()
        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()

    def create_tables(self):
        """Create all tables"""
        from app.models.base import Base
        Base.metadata.create_all(bind=self.engine)
        print("✅ Database tables created")


# Global database instance
db = Database()