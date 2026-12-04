"""User feedback FastAPI router."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.db_models import Feedback, Message
from backend.schemas.feedback import FeedbackRequest, FeedbackResponse

router = APIRouter(tags=["Feedback"])


@router.post("/feedback", response_model=FeedbackResponse, status_code=status.HTTP_201_CREATED)
def submit_feedback(payload: FeedbackRequest, db: Session = Depends(get_db)) -> FeedbackResponse:
    """Store thumbs-up / thumbs-down feedback and optional comment for an assistant message."""
    msg = (
        db.query(Message)
        .filter(
            Message.id == payload.message_id,
            Message.conversation_id == payload.conversation_id,
        )
        .first()
    )
    if msg is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target message not found in the specified conversation.",
        )

    # Update existing feedback if user changes rating on the same message
    existing = (
        db.query(Feedback)
        .filter(
            Feedback.conversation_id == payload.conversation_id,
            Feedback.message_id == payload.message_id,
        )
        .first()
    )
    if existing is not None:
        existing.rating = payload.rating
        existing.comment = payload.comment.strip() if payload.comment else None
        db.commit()
        db.refresh(existing)
        record = existing
    else:
        record = Feedback(
            conversation_id=payload.conversation_id,
            message_id=payload.message_id,
            rating=payload.rating,
            comment=payload.comment.strip() if payload.comment else None,
        )
        db.add(record)
        db.commit()
        db.refresh(record)

    return FeedbackResponse(
        id=record.id,
        conversation_id=record.conversation_id,
        message_id=record.message_id,
        rating=record.rating,
        comment=record.comment,
        created_at=record.created_at,
    )

