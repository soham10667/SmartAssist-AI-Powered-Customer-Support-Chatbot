"""Pydantic schemas for admin authentication, KB CRUD, escalations, and analytics."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    """Admin sign-in credentials."""

    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)


class TokenResponse(BaseModel):
    """JWT access token response."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int
    username: str
    role: str


class KBArticleCreate(BaseModel):
    """Payload to create a new knowledge base article."""

    title: str = Field(..., min_length=3, max_length=255)
    category: str = Field(..., min_length=2, max_length=64)
    content: str = Field(..., min_length=10)
    tags: str = Field(default="", max_length=255)
    is_active: bool = True


class KBArticleUpdate(BaseModel):
    """Payload to update an existing knowledge base article."""

    title: str | None = Field(default=None, min_length=3, max_length=255)
    category: str | None = Field(default=None, min_length=2, max_length=64)
    content: str | None = Field(default=None, min_length=10)
    tags: str | None = Field(default=None, max_length=255)
    is_active: bool | None = None


class KBArticleOut(BaseModel):
    """Knowledge base article representation."""

    id: int
    slug: str
    title: str
    category: str
    content: str
    tags: str
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class EscalationOut(BaseModel):
    """Human escalation ticket returned to admins."""

    id: int
    ticket_id: str
    conversation_id: str
    reason: str
    trigger_message: str
    confidence: float | None = None
    status: str
    admin_notes: str | None = None
    created_at: datetime
    resolved_at: datetime | None = None

    model_config = {"from_attributes": True}


class EscalationUpdate(BaseModel):
    """Payload to update an escalation ticket status."""

    status: Literal["pending", "in_review", "resolved"]
    admin_notes: str | None = Field(default=None, max_length=2000)


class AnalyticsResponse(BaseModel):
    """Aggregated operational and quality metrics for the Admin Dashboard."""

    total_conversations: int
    total_queries: int
    escalated_conversations: int
    pending_escalations: int
    total_articles: int
    feedback_total: int
    feedback_up: int
    feedback_down: int
    satisfaction_rate: float
    avg_latency_ms: float
    intent_breakdown: dict[str, int]

