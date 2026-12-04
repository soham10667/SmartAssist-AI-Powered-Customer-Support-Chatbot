"""Module 3 tests: spaCy preprocessing, intent classification, and frustration detection."""

import pytest

from backend.nlp.intent_classifier import IntentClassifier
from backend.nlp.preprocessor import NLPPreprocessor


@pytest.fixture(scope="module")
def classifier() -> IntentClassifier:
    preprocessor = NLPPreprocessor()
    return IntentClassifier(preprocessor=preprocessor)


def test_preprocessing_lemmatization_and_stopwords(classifier: IntentClassifier):
    """Verify tokenization, lemmatization, stop-word removal, and negation preservation."""
    prep = classifier.preprocessor.preprocess("My payments are not working and invoices failed!")
    assert "payment" in prep.filtered_lemmas
    assert "not" in prep.filtered_lemmas
    assert "are" not in prep.filtered_lemmas
    assert "and" not in prep.filtered_lemmas
    assert prep.exclamation_count == 1


@pytest.mark.parametrize(
    ("query", "expected_intent"),
    [
        ("Hello!", "greeting"),
        ("Hi there", "greeting"),
        ("How do I reset my forgotten password?", "account_query"),
        ("How can I enable two-factor authentication on my account?", "account_query"),
        ("Can I get a refund for my cancelled subscription invoice?", "billing_query"),
        ("My credit card payment failed when upgrading my plan.", "billing_query"),
        ("Why am I getting HTTP 429 rate limit errors on the API?", "technical_issue"),
        ("Webhooks are timing out and slow.", "technical_issue"),
        ("What are your customer support hours and SLA?", "general_faq"),
        ("I want to talk to a human agent right now.", "escalation_request"),
        ("This service is terrible and completely useless!!", "complaint"),
    ],
)
def test_intent_classification_accuracy(classifier: IntentClassifier, query: str, expected_intent: str):
    """Verify all 7 supported intents classify accurately."""
    pred = classifier.classify(query)
    assert pred.intent == expected_intent
    assert pred.confidence >= 0.45


def test_frustration_detection(classifier: IntentClassifier):
    """Verify angry/uppercase/repeated failure text triggers frustration flag."""
    pred = classifier.classify("THIS IS RIDICULOUS AND STILL BROKEN!! NOTHING WORKS!!")
    assert pred.is_frustrated is True
    assert pred.frustration_score >= 0.5


def test_greeting_with_question_is_not_pure_greeting(classifier: IntentClassifier):
    """Ensure 'Hi, how do I reset my password?' routes to account_query, not pure greeting."""
    pred = classifier.classify("Hi, how do I reset my password?")
    assert pred.is_pure_greeting is False
    assert pred.intent == "account_query"

