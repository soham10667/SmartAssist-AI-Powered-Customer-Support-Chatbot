"""Protected Admin Dashboard FastAPI router (auth, KB CRUD, analytics, escalations, logs)."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.db_models import (
    AdminUser,
    Conversation,
    Escalation,
    Feedback,
    KnowledgeArticle,
    Message,
)
from backend.schemas.admin import (
    AnalyticsResponse,
    EscalationOut,
    EscalationUpdate,
    KBArticleCreate,
    KBArticleOut,
    KBArticleUpdate,
    LoginRequest,
    TokenResponse,
)
from backend.schemas.chat import ConversationSummaryOut
from backend.services.auth_service import (
    authenticate_admin,
    create_access_token,
    get_current_admin,
)
from backend.services.memory_service import MemoryService

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.post("/login", response_model=TokenResponse)
def admin_login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Authenticate an administrator and return a signed JWT Bearer token."""
    user = authenticate_admin(db=db, username=payload.username, password=payload.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )

    token, expires_in = create_access_token(
        username=user.username,
        role=user.role,
        settings=request.app.state.settings,
    )
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        username=user.username,
        role=user.role,
    )


@router.get("/knowledge", response_model=list[KBArticleOut])
def list_knowledge_articles(
    category: str | None = None,
    _admin: AdminUser = Depends(get_current_admin),
    request: Request = None,
    db: Session = Depends(get_db),
) -> list[KnowledgeArticle]:
    """List all knowledge base articles for admin management."""
    return request.app.state.kb_service.list_articles(db=db, category=category)


@router.post("/knowledge", response_model=KBArticleOut, status_code=status.HTTP_201_CREATED)
def create_knowledge_article(
    payload: KBArticleCreate,
    request: Request,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> KnowledgeArticle:
    """Create a new knowledge base article and immediately index it into ChromaDB."""
    return request.app.state.kb_service.create_article(
        db=db,
        title=payload.title,
        category=payload.category,
        content=payload.content,
        tags=payload.tags,
        is_active=payload.is_active,
    )


@router.put("/knowledge/{article_id}", response_model=KBArticleOut)
def update_knowledge_article(
    article_id: int,
    payload: KBArticleUpdate,
    request: Request,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> KnowledgeArticle:
    """Update a knowledge base article and re-index it dynamically without redeploying."""
    kb_service = request.app.state.kb_service
    article = kb_service.get_article(db=db, article_id=article_id)
    if article is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge article not found.")

    return kb_service.update_article(
        db=db,
        article=article,
        title=payload.title,
        category=payload.category,
        content=payload.content,
        tags=payload.tags,
        is_active=payload.is_active,
    )


@router.delete("/knowledge/{article_id}")
def delete_knowledge_article(
    article_id: int,
    request: Request,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> dict[str, str | int]:
    """Delete a knowledge base article from SQLite and ChromaDB."""
    kb_service = request.app.state.kb_service
    article = kb_service.get_article(db=db, article_id=article_id)
    if article is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge article not found.")

    kb_service.delete_article(db=db, article=article)
    return {"status": "deleted", "article_id": article_id}


@router.get("/analytics", response_model=AnalyticsResponse)
def get_analytics(
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> AnalyticsResponse:
    """Retrieve aggregate KPIs, feedback statistics, latency, and intent breakdown."""
    total_conversations = db.query(func.count(Conversation.id)).scalar() or 0
    total_queries = db.query(func.count(Message.id)).filter(Message.role == "user").scalar() or 0
    escalated_conversations = (
        db.query(func.count(func.distinct(Escalation.conversation_id))).scalar() or 0
    )
    pending_escalations = (
        db.query(func.count(Escalation.id)).filter(Escalation.status == "pending").scalar() or 0
    )
    total_articles = (
        db.query(func.count(KnowledgeArticle.id)).filter(KnowledgeArticle.is_active.is_(True)).scalar() or 0
    )

    feedback_up = db.query(func.count(Feedback.id)).filter(Feedback.rating == "up").scalar() or 0
    feedback_down = db.query(func.count(Feedback.id)).filter(Feedback.rating == "down").scalar() or 0
    feedback_total = feedback_up + feedback_down
    satisfaction_rate = round((feedback_up / feedback_total) * 100, 1) if feedback_total > 0 else 0.0

    avg_latency = (
        db.query(func.avg(Message.latency_ms))
        .filter(Message.role == "assistant", Message.latency_ms.is_not(None))
        .scalar()
    )
    avg_latency_ms = round(float(avg_latency or 0.0), 2)

    intent_rows = (
        db.query(Message.intent, func.count(Message.id))
        .filter(Message.role == "user", Message.intent.is_not(None))
        .group_by(Message.intent)
        .all()
    )
    intent_breakdown = {intent: count for intent, count in intent_rows}

    return AnalyticsResponse(
        total_conversations=total_conversations,
        total_queries=total_queries,
        escalated_conversations=escalated_conversations,
        pending_escalations=pending_escalations,
        total_articles=total_articles,
        feedback_total=feedback_total,
        feedback_up=feedback_up,
        feedback_down=feedback_down,
        satisfaction_rate=satisfaction_rate,
        avg_latency_ms=avg_latency_ms,
        intent_breakdown=intent_breakdown,
    )


@router.get("/escalations", response_model=list[EscalationOut])
def list_escalations(
    status_filter: str | None = None,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> list[Escalation]:
    """List escalation tickets for human support review."""
    query = db.query(Escalation)
    if status_filter:
        query = query.filter(Escalation.status == status_filter)
    return query.order_by(Escalation.created_at.desc()).all()


@router.patch("/escalations/{ticket_id}", response_model=EscalationOut)
def update_escalation(
    ticket_id: str,
    payload: EscalationUpdate,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> Escalation:
    """Update escalation status (pending -> in_review -> resolved) and admin notes."""
    esc = db.query(Escalation).filter(Escalation.ticket_id == ticket_id).first()
    if esc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Escalation ticket not found.")

    esc.status = payload.status
    if payload.admin_notes is not None:
        esc.admin_notes = payload.admin_notes.strip()

    if payload.status == "resolved":
        esc.resolved_at = datetime.now(timezone.utc)
        conv = db.query(Conversation).filter(Conversation.id == esc.conversation_id).first()
        if conv is not None:
            conv.status = "resolved"
    else:
        esc.resolved_at = None

    db.commit()
    db.refresh(esc)
    return esc


@router.get("/conversations", response_model=list[ConversationSummaryOut])
def list_admin_conversations(
    limit: int = 50,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> list[ConversationSummaryOut]:
    """Retrieve recent conversation logs for admin audit."""
    items = MemoryService.list_conversations(db=db, limit=limit)
    return [ConversationSummaryOut(**item) for item in items]


@router.get("/feedback")
def list_admin_feedback(
    limit: int = 50,
    _admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> list[dict]:
    """Retrieve recent feedback submissions with message context."""
    rows = (
        db.query(Feedback, Message)
        .join(Message, Feedback.message_id == Message.id)
        .order_by(Feedback.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": fb.id,
            "conversation_id": fb.conversation_id,
            "message_id": fb.message_id,
            "rating": fb.rating,
            "comment": fb.comment,
            "assistant_excerpt": msg.content[:140],
            "created_at": fb.created_at,
        }
        for fb, msg in rows
    ]

