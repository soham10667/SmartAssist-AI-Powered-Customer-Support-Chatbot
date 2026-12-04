"""SQLite-backed conversation memory manager with sliding-window context."""

import json
import uuid

from sqlalchemy.orm import Session

from backend.models.db_models import Conversation, Message


class MemoryService:
    """Manages chat sessions, message persistence, and sliding-window context retrieval."""

    @staticmethod
    def get_or_create_conversation(
        db: Session,
        session_id: str | None = None,
        user_label: str | None = None,
    ) -> Conversation:
        """Fetch an existing conversation by ID or create a new session."""
        if session_id:
            conv = db.query(Conversation).filter(Conversation.id == session_id).first()
            if conv is not None:
                return conv

        new_id = session_id or f"sess-{uuid.uuid4().hex[:12]}"
        conv = Conversation(id=new_id, user_label=user_label or "Customer", status="active")
        db.add(conv)
        db.commit()
        db.refresh(conv)
        return conv

    @staticmethod
    def add_message(
        db: Session,
        conversation_id: str,
        role: str,
        content: str,
        intent: str | None = None,
        confidence: float | None = None,
        sources: list[dict[str, str]] | None = None,
        latency_ms: float | None = None,
    ) -> Message:
        """Persist a single chat turn to SQLite."""
        msg = Message(
            conversation_id=conversation_id,
            role=role,
            content=content,
            intent=intent,
            confidence=confidence,
            sources_json=json.dumps(sources) if sources else None,
            latency_ms=latency_ms,
        )
        db.add(msg)
        db.commit()
        db.refresh(msg)
        return msg

    @staticmethod
    def get_sliding_window(
        db: Session,
        conversation_id: str,
        window_size: int = 8,
        exclude_latest_id: int | None = None,
    ) -> list[dict[str, str]]:
        """Return the most recent N messages in chronological order for LLM context."""
        query = db.query(Message).filter(Message.conversation_id == conversation_id)
        if exclude_latest_id is not None:
            query = query.filter(Message.id != exclude_latest_id)
        recent = query.order_by(Message.id.desc()).limit(window_size).all()
        recent.reverse()
        return [{"role": m.role, "content": m.content} for m in recent]

    @staticmethod
    def get_history(db: Session, conversation_id: str) -> tuple[Conversation | None, list[Message]]:
        """Return the conversation metadata and full chronological message list."""
        conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
        if conv is None:
            return None, []
        messages = (
            db.query(Message)
            .filter(Message.conversation_id == conversation_id)
            .order_by(Message.id.asc())
            .all()
        )
        return conv, messages

    @staticmethod
    def list_conversations(db: Session, limit: int = 30) -> list[dict]:
        """List recent conversations with message counts and preview text."""
        convs = db.query(Conversation).order_by(Conversation.updated_at.desc()).limit(limit).all()
        items: list[dict] = []
        for conv in convs:
            msgs = conv.messages
            last_msg = msgs[-1].content[:100] if msgs else ""
            first_user = next((m.content[:80] for m in msgs if m.role == "user"), "New Conversation")
            items.append(
                {
                    "session_id": conv.id,
                    "title": first_user,
                    "status": conv.status,
                    "message_count": len(msgs),
                    "preview": last_msg,
                    "created_at": conv.created_at,
                    "updated_at": conv.updated_at,
                }
            )
        return items

    @staticmethod
    def clear_conversation(db: Session, conversation_id: str) -> bool:
        """Delete a conversation and all cascaded messages/escalations."""
        conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
        if conv is None:
            return False
        db.delete(conv)
        db.commit()
        return True

