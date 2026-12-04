"""Pydantic schemas for chat and conversation history endpoints."""

from datetime import datetime
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    """Incoming customer message payload for POST /chat."""

    session_id: str | None = Field(default=None, max_length=64)
    message: str = Field(..., min_length=1, max_length=2000)
    user_label: str | None = Field(default=None, max_length=100)


class SourceReference(BaseModel):
    """Knowledge base citation returned alongside an assistant reply."""

    slug: str
    title: str
    category: str


class ChatResponse(BaseModel):
    """Structured response returned by POST /chat."""

    session_id: str
    message_id: int
    reply: str
    intent: str
    intent_confidence: float
    retrieval_confidence: float
    sources: list[SourceReference] = []
    escalated: bool = False
    escalation_ticket_id: str | None = None
    escalation_notice: str | None = None
    cached: bool = False
    used_fallback: bool = False
    latency_ms: float


class HistoryMessageOut(BaseModel):
    """Single message record inside GET /history."""

    id: int
    role: str
    content: str
    intent: str | None = None
    confidence: float | None = None
    sources: list[SourceReference] = []
    latency_ms: float | None = None
    created_at: datetime


class HistoryResponse(BaseModel):
    """Full conversation transcript returned by GET /history."""

    session_id: str
    status: str
    messages: list[HistoryMessageOut]


class ConversationSummaryOut(BaseModel):
    """Summary entry for listing recent chat sessions."""

    session_id: str
    title: str
    status: str
    message_count: int
    preview: str
    created_at: datetime
    updated_at: datetime

