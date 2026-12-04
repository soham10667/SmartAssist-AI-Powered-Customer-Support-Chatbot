"""Shared pytest fixtures for SmartAssist tests."""

import pytest
from sqlalchemy.orm import Session, sessionmaker

from backend.database import Base, create_db_engine, init_db


@pytest.fixture
def db_session(tmp_path) -> Session:
    """Provide an isolated SQLite database session per test."""
    db_file = tmp_path / "test_smartassist.db"
    test_engine = create_db_engine(f"sqlite:///{db_file.as_posix()}")
    init_db(target_engine=test_engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()

