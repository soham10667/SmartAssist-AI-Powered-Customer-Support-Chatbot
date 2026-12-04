"""Automatic human escalation engine and ticket persistence."""

from dataclasses import dataclass
import uuid

from sqlalchemy.orm import Session

from backend.models.db_models import Conversation, Escalation, Message
from backend.nlp.intent_classifier import IntentPrediction


@dataclass
class EscalationDecision:
    """Result of evaluating whether a query requires human support escalation."""

    should_escalate: bool
    reason: str | None = None
    ticket_id: str | None = None
    notice_message: str | None = None


class EscalationService:
    """Evaluates confidence, frustration, explicit requests, and unresolved loops."""

    def __init__(self, confidence_threshold: float = 0.38) -> None:
        self.confidence_threshold = confidence_threshold

    def evaluate_and_record(
        self,
        db: Session,
        conversation: Conversation,
        user_message: str,
        intent_pred: IntentPrediction,
        retrieval_confidence: float,
        llm_unable_to_resolve: bool = False,
    ) -> EscalationDecision:
        """Determine if human escalation is needed and create an Escalation ticket if so."""
        reason: str | None = None

        if intent_pred.intent == "escalation_request":
            reason = "explicit_request"
        elif intent_pred.is_frustrated:
            reason = "user_frustration"
        elif llm_unable_to_resolve:
            reason = "unresolved_issue"
        elif not intent_pred.is_pure_greeting and retrieval_confidence < self.confidence_threshold:
            # Check if this is a short conversational follow-up with prior context
            prior_assistant_msgs = (
                db.query(Message)
                .filter(
                    Message.conversation_id == conversation.id,
                    Message.role == "assistant",
                )
                .count()
            )
            if prior_assistant_msgs == 0 or len(intent_pred.preprocessed.tokens) >= 4:
                reason = "low_confidence"

        if reason is None:
            # Also check for repeated unresolved technical/complaint turns in the same session
            prior_low_conf = (
                db.query(Message)
                .filter(
                    Message.conversation_id == conversation.id,
                    Message.role == "assistant",
                    Message.confidence.is_not(None),
                    Message.confidence < self.confidence_threshold,
                )
                .count()
            )
            if prior_low_conf >= 2 and intent_pred.intent in {"technical_issue", "complaint"}:
                reason = "unresolved_issue"

        if reason is None:
            return EscalationDecision(should_escalate=False)

        # Reuse open pending ticket for the same session if one already exists
        existing_pending = (
            db.query(Escalation)
            .filter(
                Escalation.conversation_id == conversation.id,
                Escalation.status == "pending",
            )
            .first()
        )
        if existing_pending is not None:
            return EscalationDecision(
                should_escalate=True,
                reason=reason,
                ticket_id=existing_pending.ticket_id,
                notice_message=(
                    f"Your request has been added to existing escalation ticket "
                    f"**{existing_pending.ticket_id}** in our human support queue. "
                    f"No live agent is connected in chat right now, and a specialist will review your case."
                ),
            )

        ticket_id = f"ESC-{uuid.uuid4().hex[:6].upper()}"
        escalation = Escalation(
            ticket_id=ticket_id,
            conversation_id=conversation.id,
            reason=reason,
            trigger_message=user_message[:1000],
            confidence=round(retrieval_confidence, 4),
            status="pending",
        )
        conversation.status = "escalated"
        db.add(escalation)
        db.commit()

        return EscalationDecision(
            should_escalate=True,
            reason=reason,
            ticket_id=ticket_id,
            notice_message=(
                f"I've logged escalation ticket **{ticket_id}** for our human support team "
                f"(reason: `{reason.replace('_', ' ')}`). A live agent has not been connected automatically, "
                f"but your conversation context is saved in the support queue for review."
            ),
        )

