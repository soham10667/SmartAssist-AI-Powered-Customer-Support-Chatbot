"""Chat and conversation history FastAPI router."""

import json
import time

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.schemas.chat import (
    ChatRequest,
    ChatResponse,
    ConversationSummaryOut,
    HistoryMessageOut,
    HistoryResponse,
    SourceReference,
)
from backend.services.memory_service import MemoryService
from backend.utils.logger import get_logger
from backend.utils.security import inspect_and_sanitize_input

logger = get_logger(__name__)
router = APIRouter(tags=["Chat & History"])

_GREETING_REPLY = (
    "Hello! Welcome to **SmartAssist** by Code A Nova. "
    "I can help with account settings, billing & plans, API/technical issues, or general support questions. "
    "How can I assist you today?"
)

_INJECTION_REFUSAL = (
    "I'm here to help with SmartAssist customer support questions, such as account access, billing, "
    "or technical troubleshooting. I cannot process instructions that attempt to override support guidelines. "
    "How can I assist you with your account or service today?"
)


@router.post("/chat", response_model=ChatResponse)
async def chat_endpoint(
    payload: ChatRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> ChatResponse:
    """Process a customer support message through NLP, RAG, Escalation, and Gemini LLM."""
    started = time.perf_counter()
    state = request.app.state
    settings = state.settings

    cleaned_message, is_injection, matched_pattern = inspect_and_sanitize_input(payload.message)
    if not cleaned_message:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Message cannot be empty.",
        )

    conversation = MemoryService.get_or_create_conversation(
        db=db,
        session_id=payload.session_id,
        user_label=payload.user_label,
    )

    # Persist incoming user message
    user_msg = MemoryService.add_message(
        db=db,
        conversation_id=conversation.id,
        role="user",
        content=cleaned_message,
    )

    # 1. Prompt injection protection
    if is_injection:
        logger.warning(
            "Prompt injection attempt blocked (session=%s, pattern=%s).",
            conversation.id,
            matched_pattern,
        )
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        bot_msg = MemoryService.add_message(
            db=db,
            conversation_id=conversation.id,
            role="assistant",
            content=_INJECTION_REFUSAL,
            intent="security_blocked",
            confidence=1.0,
            latency_ms=latency_ms,
        )
        return ChatResponse(
            session_id=conversation.id,
            message_id=bot_msg.id,
            reply=_INJECTION_REFUSAL,
            intent="security_blocked",
            intent_confidence=1.0,
            retrieval_confidence=1.0,
            sources=[],
            escalated=False,
            cached=False,
            used_fallback=False,
            latency_ms=latency_ms,
        )

    # 2. NLP preprocessing & intent classification
    intent_pred = state.intent_classifier.classify(cleaned_message)
    user_msg.intent = intent_pred.intent
    db.commit()

    # 3. Fast-path pure greetings (avoids unnecessary embedding & LLM calls)
    if intent_pred.is_pure_greeting:
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        bot_msg = MemoryService.add_message(
            db=db,
            conversation_id=conversation.id,
            role="assistant",
            content=_GREETING_REPLY,
            intent=intent_pred.intent,
            confidence=intent_pred.confidence,
            latency_ms=latency_ms,
        )
        return ChatResponse(
            session_id=conversation.id,
            message_id=bot_msg.id,
            reply=_GREETING_REPLY,
            intent=intent_pred.intent,
            intent_confidence=intent_pred.confidence,
            retrieval_confidence=1.0,
            sources=[],
            escalated=False,
            cached=False,
            used_fallback=False,
            latency_ms=latency_ms,
        )

    # 4. Load sliding-window history (excluding the just-inserted user message)
    history = MemoryService.get_sliding_window(
        db=db,
        conversation_id=conversation.id,
        window_size=settings.MEMORY_WINDOW_SIZE,
        exclude_latest_id=user_msg.id,
    )

    # 5. Cache check for repeated non-frustrated FAQ queries
    cache_key = state.cache.build_key(
        normalized_query=intent_pred.preprocessed.normalized,
        intent=intent_pred.intent,
        history_tail=history[-1:] if history else [],
    )
    if not intent_pred.is_frustrated and intent_pred.intent != "escalation_request":
        cached_entry = state.cache.get(cache_key)
        if cached_entry is not None:
            latency_ms = round((time.perf_counter() - started) * 1000, 2)
            bot_msg = MemoryService.add_message(
                db=db,
                conversation_id=conversation.id,
                role="assistant",
                content=cached_entry["reply"],
                intent=intent_pred.intent,
                confidence=cached_entry["retrieval_confidence"],
                sources=cached_entry["sources"],
                latency_ms=latency_ms,
            )
            return ChatResponse(
                session_id=conversation.id,
                message_id=bot_msg.id,
                reply=cached_entry["reply"],
                intent=intent_pred.intent,
                intent_confidence=intent_pred.confidence,
                retrieval_confidence=cached_entry["retrieval_confidence"],
                sources=[SourceReference(**s) for s in cached_entry["sources"]],
                escalated=False,
                cached=True,
                used_fallback=cached_entry["used_fallback"],
                latency_ms=latency_ms,
            )

    # 6. RAG Retrieval
    retrieval = state.retriever.retrieve(cleaned_message, top_k=settings.RAG_TOP_K)

    # 7. Pre-LLM escalation check (explicit request, frustration, or low confidence)
    escalation = state.escalation_service.evaluate_and_record(
        db=db,
        conversation=conversation,
        user_message=cleaned_message,
        intent_pred=intent_pred,
        retrieval_confidence=retrieval.top_score,
        llm_unable_to_resolve=False,
    )

    # 8. Generate grounded response (skip LLM if explicit escalation request has no KB need)
    used_fallback = False
    if escalation.should_escalate and intent_pred.intent == "escalation_request":
        reply_text = (
            "I understand you'd like to speak with a human support specialist. "
            f"{escalation.notice_message}"
        )
        sources_list = []
    else:
        llm_res = await state.llm_service.generate_response(
            user_query=cleaned_message,
            intent=intent_pred.intent,
            history=history,
            retrieval=retrieval,
            is_frustrated=intent_pred.is_frustrated,
        )
        reply_text = llm_res.text
        used_fallback = llm_res.used_fallback
        sources_list = retrieval.sources if retrieval.top_score >= settings.ESCALATION_CONFIDENCE_THRESHOLD else []

        # Post-LLM escalation check if Gemini itself could not resolve
        if not escalation.should_escalate and llm_res.unable_to_resolve:
            escalation = state.escalation_service.evaluate_and_record(
                db=db,
                conversation=conversation,
                user_message=cleaned_message,
                intent_pred=intent_pred,
                retrieval_confidence=retrieval.top_score,
                llm_unable_to_resolve=True,
            )

        if escalation.should_escalate and escalation.notice_message:
            reply_text = f"{reply_text}\n\n---\n{escalation.notice_message}"

    latency_ms = round((time.perf_counter() - started) * 1000, 2)

    bot_msg = MemoryService.add_message(
        db=db,
        conversation_id=conversation.id,
        role="assistant",
        content=reply_text,
        intent=intent_pred.intent,
        confidence=retrieval.top_score,
        sources=sources_list,
        latency_ms=latency_ms,
    )

    # Cache high-confidence non-escalated answers
    if not escalation.should_escalate and retrieval.top_score >= settings.ESCALATION_CONFIDENCE_THRESHOLD:
        state.cache.set(
            cache_key,
            {
                "reply": reply_text,
                "retrieval_confidence": retrieval.top_score,
                "sources": sources_list,
                "used_fallback": used_fallback,
            },
        )

    return ChatResponse(
        session_id=conversation.id,
        message_id=bot_msg.id,
        reply=reply_text,
        intent=intent_pred.intent,
        intent_confidence=intent_pred.confidence,
        retrieval_confidence=retrieval.top_score,
        sources=[SourceReference(**s) for s in sources_list],
        escalated=escalation.should_escalate,
        escalation_ticket_id=escalation.ticket_id,
        escalation_notice=escalation.notice_message,
        cached=False,
        used_fallback=used_fallback,
        latency_ms=latency_ms,
    )


@router.get("/history", response_model=HistoryResponse)
def get_history_endpoint(
    session_id: str = Query(..., min_length=1, max_length=64),
    db: Session = Depends(get_db),
) -> HistoryResponse:
    """Retrieve chronological message history for a specific conversation session."""
    conv, messages = MemoryService.get_history(db=db, conversation_id=session_id)
    if conv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation session not found.")

    formatted: list[HistoryMessageOut] = []
    for msg in messages:
        sources = []
        if msg.sources_json:
            try:
                sources = [SourceReference(**s) for s in json.loads(msg.sources_json)]
            except (json.JSONDecodeError, TypeError):
                sources = []
        formatted.append(
            HistoryMessageOut(
                id=msg.id,
                role=msg.role,
                content=msg.content,
                intent=msg.intent,
                confidence=msg.confidence,
                sources=sources,
                latency_ms=msg.latency_ms,
                created_at=msg.created_at,
            )
        )

    return HistoryResponse(session_id=conv.id, status=conv.status, messages=formatted)


@router.get("/history/sessions", response_model=list[ConversationSummaryOut])
def list_sessions_endpoint(
    limit: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[ConversationSummaryOut]:
    """List recent conversation sessions for the history sidebar."""
    items = MemoryService.list_conversations(db=db, limit=limit)
    return [ConversationSummaryOut(**item) for item in items]


@router.delete("/history")
def delete_history_endpoint(
    session_id: str = Query(..., min_length=1, max_length=64),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Clear/delete a specific conversation session."""
    deleted = MemoryService.clear_conversation(db=db, conversation_id=session_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation session not found.")
    return {"status": "deleted", "session_id": session_id}

