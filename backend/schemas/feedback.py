"""Pydantic schemas for user feedback endpoints."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class FeedbackRequest(BaseModel):
    """Payload for POST /feedback."""

    conversation_id: str = Field(..., min_length=1, max_length=64)
    message_id: int = Field(..., ge=1)
    rating: Literal["up", "down"]
    comment: str | None = Field(default=None, max_length=1000)


class FeedbackResponse(BaseModel):
    """Stored feedback record returned by POST /feedback."""

    id: int
    conversation_id: str
    message_id: int
    rating: str
    comment: str | None = None
    created_at: datetime
    status_message: str = "Thank you for your feedback!"

