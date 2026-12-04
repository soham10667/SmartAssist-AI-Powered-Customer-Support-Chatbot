"""Module 1 tests: configuration, SQLite schema creation, and ORM relationships."""

from sqlalchemy import inspect

from backend.config import Settings
from backend.models.db_models import (
    AdminUser,
    Conversation,
    Escalation,
    Feedback,
    KnowledgeArticle,
    Message,
)


def test_settings_defaults():
    """Verify default configuration values load cleanly."""
    settings = Settings(_env_file=None)
    assert settings.APP_NAME == "SmartAssist"
    assert settings.EMBEDDING_MODEL == "all-MiniLM-L6-v2"
    assert settings.MEMORY_WINDOW_SIZE >= 1
    assert 0.0 < settings.ESCALATION_CONFIDENCE_THRESHOLD < 1.0


def test_database_tables_created(db_session):
    """Verify all expected SQLite tables are initialized."""
    inspector = inspect(db_session.bind)
    tables = set(inspector.get_table_names())
    expected = {
        "conversations",
        "messages",
        "escalations",
        "feedback",
        "knowledge_articles",
        "admin_users",
    }
    assert expected.issubset(tables)


def test_conversation_message_escalation_feedback_cascade(db_session):
    """Verify ORM inserts, foreign keys, and cascade deletes work properly."""
    conv = Conversation(id="sess-test-001", user_label="Test User")
    db_session.add(conv)
    db_session.flush()

    user_msg = Message(
        conversation_id=conv.id,
        role="user",
        content="How do I reset my password?",
        intent="account_query",
    )
    bot_msg = Message(
        conversation_id=conv.id,
        role="assistant",
        content="Go to Settings -> Security -> Reset Password.",
        intent="account_query",
        confidence=0.89,
        latency_ms=142.5,
    )
    db_session.add_all([user_msg, bot_msg])
    db_session.flush()

    fb = Feedback(
        conversation_id=conv.id,
        message_id=bot_msg.id,
        rating="up",
        comment="Very helpful!",
    )
    esc = Escalation(
        ticket_id="ESC-0001",
        conversation_id=conv.id,
        reason="explicit_request",
        trigger_message="Connect me to an agent",
        confidence=0.95,
    )
    article = KnowledgeArticle(
        slug="account-password-reset",
        title="How to Reset Your Password",
        category="account",
        content="# Password Reset\nUse the Forgot Password link.",
        tags="password,account",
    )
    admin = AdminUser(
        username="admin",
        password_hash="hashed_secret",
        role="admin",
    )
    db_session.add_all([fb, esc, article, admin])
    db_session.commit()

    assert db_session.query(Message).count() == 2
    assert db_session.query(Feedback).count() == 1
    assert db_session.query(Escalation).count() == 1
    assert db_session.query(KnowledgeArticle).count() == 1
    assert db_session.query(AdminUser).count() == 1

    # Cascade delete check
    db_session.delete(conv)
    db_session.commit()
    assert db_session.query(Message).count() == 0
    assert db_session.query(Feedback).count() == 0
    assert db_session.query(Escalation).count() == 0

