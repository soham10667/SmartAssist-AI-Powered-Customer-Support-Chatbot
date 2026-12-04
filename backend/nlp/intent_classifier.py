"""Rule-augmented spaCy intent, frustration, and complexity classifier."""

from dataclasses import dataclass
import re

from backend.nlp.preprocessor import NLPPreprocessor, PreprocessedText

INTENT_LABELS = (
    "greeting",
    "escalation_request",
    "complaint",
    "billing_query",
    "account_query",
    "technical_issue",
    "general_faq",
)

_GREETING_EXACT = {
    "hi",
    "hello",
    "hey",
    "hiya",
    "howdy",
    "good morning",
    "good afternoon",
    "good evening",
    "greetings",
    "thanks",
    "thank you",
    "bye",
    "goodbye",
}

_ESCALATION_PHRASES = (
    "human agent",
    "real person",
    "live agent",
    "live support",
    "human support",
    "speak to a human",
    "talk to a human",
    "speak to an agent",
    "talk to an agent",
    "speak to someone",
    "talk to someone",
    "customer representative",
    "support representative",
    "transfer me",
    "connect me",
    "escalate",
    "supervisor",
    "manager",
)

_COMPLAINT_PHRASES = (
    "not happy",
    "very disappointed",
    "waste of time",
    "terrible service",
    "worst support",
    "still broken",
    "still not working",
    "nothing works",
    "fed up",
    "unacceptable",
    "ridiculous",
)

_COMPLAINT_LEMMAS = {
    "complain",
    "complaint",
    "terrible",
    "horrible",
    "awful",
    "worst",
    "useless",
    "broken",
    "disappointed",
    "unacceptable",
    "frustrate",
    "frustrated",
    "frustrating",
    "angry",
    "furious",
    "annoyed",
    "scam",
    "pathetic",
    "ridiculous",
    "suck",
}

_BILLING_PHRASES = (
    "refund policy",
    "money back",
    "credit card",
    "debit card",
    "payment method",
    "failed payment",
    "billing cycle",
    "cancel subscription",
    "annual billing",
    "pricing plan",
    "upgrade plan",
    "downgrade plan",
)

_BILLING_LEMMAS = {
    "bill",
    "billing",
    "invoice",
    "receipt",
    "payment",
    "pay",
    "charge",
    "charged",
    "refund",
    "subscription",
    "subscribe",
    "plan",
    "pricing",
    "price",
    "cost",
    "card",
    "cancel",
    "renewal",
    "renew",
    "upgrade",
    "downgrade",
    "vat",
    "gst",
    "tax",
    "discount",
    "trial",
}

_ACCOUNT_PHRASES = (
    "reset password",
    "forgot password",
    "change password",
    "two factor",
    "two-factor",
    "2fa",
    "change email",
    "delete account",
    "deactivate account",
    "account locked",
    "single sign",
    "sign out",
    "team member",
)

_ACCOUNT_LEMMAS = {
    "account",
    "password",
    "login",
    "signin",
    "sign",
    "logout",
    "2fa",
    "mfa",
    "authenticator",
    "profile",
    "email",
    "lock",
    "locked",
    "suspend",
    "suspended",
    "role",
    "permission",
    "invite",
    "team",
    "sso",
    "saml",
    "session",
    "deactivate",
    "delete",
    "username",
}

_TECHNICAL_PHRASES = (
    "api key",
    "rate limit",
    "error code",
    "not working",
    "slow response",
    "clear cache",
    "webhook",
    "429",
    "500",
    "401",
    "403",
    "404",
)

_TECHNICAL_LEMMAS = {
    "api",
    "error",
    "bug",
    "crash",
    "timeout",
    "slow",
    "latency",
    "webhook",
    "integration",
    "slack",
    "zapier",
    "export",
    "csv",
    "json",
    "browser",
    "cache",
    "chrome",
    "safari",
    "firefox",
    "endpoint",
    "token",
    "bearer",
    "rate",
    "limit",
    "fail",
    "issue",
    "troubleshoot",
    "debug",
    "connect",
}

_GENERAL_FAQ_LEMMAS = {
    "hour",
    "hours",
    "sla",
    "privacy",
    "gdpr",
    "security",
    "soc2",
    "encrypt",
    "encryption",
    "status",
    "uptime",
    "maintenance",
    "mobile",
    "app",
    "roadmap",
    "feature",
    "start",
    "started",
    "onboarding",
    "support",
    "help",
    "available",
    "policy",
}


@dataclass
class IntentPrediction:
    """Result of NLP intent, frustration, and complexity analysis."""

    intent: str
    confidence: float
    is_pure_greeting: bool
    frustration_score: float
    is_frustrated: bool
    is_complex: bool
    preprocessed: PreprocessedText


class IntentClassifier:
    """Classifies customer queries into 7 intents and scores user frustration."""

    def __init__(self, preprocessor: NLPPreprocessor | None = None) -> None:
        self.preprocessor = preprocessor or NLPPreprocessor()

    def classify(self, text: str) -> IntentPrediction:
        """Analyze text using spaCy preprocessing + weighted domain/frustration rules."""
        prep = self.preprocessor.preprocess(text)
        norm = re.sub(r"[^\w\s]", "", prep.normalized).strip()
        lemma_set = set(prep.lemmas)
        token_count = len(prep.tokens)

        # 1. Pure greeting fast-path (short greeting with no substantive question)
        if norm in _GREETING_EXACT or (
            token_count <= 4
            and any(norm.startswith(g) for g in ("hi", "hello", "hey", "good morning", "good afternoon", "good evening"))
            and not (lemma_set & (_BILLING_LEMMAS | _ACCOUNT_LEMMAS | _TECHNICAL_LEMMAS | _COMPLAINT_LEMMAS))
        ):
            return IntentPrediction(
                intent="greeting",
                confidence=0.95,
                is_pure_greeting=True,
                frustration_score=0.0,
                is_frustrated=False,
                is_complex=False,
                preprocessed=prep,
            )

        # 2. Compute frustration score
        frustration = 0.0
        for phrase in _COMPLAINT_PHRASES:
            if phrase in prep.normalized:
                frustration += 0.35
        frustration_hits = len(lemma_set & _COMPLAINT_LEMMAS)
        frustration += min(0.6, frustration_hits * 0.25)
        if prep.uppercase_ratio >= 0.5:
            frustration += 0.25
        if prep.exclamation_count >= 2:
            frustration += 0.2
        if "not" in lemma_set and ("work" in lemma_set or "help" in lemma_set or "resolve" in lemma_set):
            frustration += 0.15
        frustration_score = round(min(1.0, frustration), 3)
        is_frustrated = frustration_score >= 0.5

        # 3. Explicit escalation request detection
        esc_score = 0.0
        for phrase in _ESCALATION_PHRASES:
            if phrase in prep.normalized:
                esc_score += 0.6
        if {"human", "agent"} <= lemma_set or {"real", "person"} <= lemma_set or "escalate" in lemma_set:
            esc_score += 0.6

        if esc_score >= 0.55:
            return IntentPrediction(
                intent="escalation_request",
                confidence=round(min(0.98, 0.75 + esc_score * 0.2), 3),
                is_pure_greeting=False,
                frustration_score=frustration_score,
                is_frustrated=is_frustrated,
                is_complex=token_count > 25,
                preprocessed=prep,
            )

        # 4. Score domain intents
        scores: dict[str, float] = {
            "billing_query": self._score_domain(prep.normalized, lemma_set, _BILLING_PHRASES, _BILLING_LEMMAS),
            "account_query": self._score_domain(prep.normalized, lemma_set, _ACCOUNT_PHRASES, _ACCOUNT_LEMMAS),
            "technical_issue": self._score_domain(prep.normalized, lemma_set, _TECHNICAL_PHRASES, _TECHNICAL_LEMMAS),
            "complaint": self._score_domain(prep.normalized, lemma_set, _COMPLAINT_PHRASES, _COMPLAINT_LEMMAS),
            "general_faq": self._score_domain(prep.normalized, lemma_set, (), _GENERAL_FAQ_LEMMAS) * 0.85,
        }

        # Boost complaint when frustration is clear and no strong specific domain dominates
        if is_frustrated:
            scores["complaint"] += 0.45

        best_intent = max(scores, key=lambda k: scores[k])
        best_score = scores[best_intent]

        if best_score < 0.25:
            # Check if greeting started a longer unknown query
            if any(norm.startswith(g) for g in ("hi ", "hello ", "hey ")) and token_count <= 5:
                return IntentPrediction(
                    intent="greeting",
                    confidence=0.82,
                    is_pure_greeting=True,
                    frustration_score=frustration_score,
                    is_frustrated=is_frustrated,
                    is_complex=False,
                    preprocessed=prep,
                )
            best_intent = "general_faq"
            confidence = 0.45
        else:
            confidence = round(min(0.96, 0.52 + best_score * 0.35), 3)

        # Complexity heuristic: long multi-clause message or multiple domain overlaps
        active_domains = sum(1 for k in ("billing_query", "account_query", "technical_issue") if scores[k] >= 0.45)
        is_complex = token_count >= 28 or active_domains >= 2

        return IntentPrediction(
            intent=best_intent,
            confidence=confidence,
            is_pure_greeting=False,
            frustration_score=frustration_score,
            is_frustrated=is_frustrated,
            is_complex=is_complex,
            preprocessed=prep,
        )

    @staticmethod
    def _score_domain(
        normalized_text: str,
        lemma_set: set[str],
        phrases: tuple[str, ...],
        lemmas: set[str],
    ) -> float:
        phrase_hits = sum(1 for p in phrases if p in normalized_text)
        lemma_hits = len(lemma_set & lemmas)
        return phrase_hits * 0.55 + lemma_hits * 0.3

