"""spaCy-based text preprocessing: tokenization, lemmatization, and stop-word filtering."""

from dataclasses import dataclass
import re

import spacy
from spacy.language import Language

from backend.utils.logger import get_logger

logger = get_logger(__name__)

# Keep negation & modality tokens because they carry critical support intent/frustration cues
_PRESERVED_STOPWORDS = {
    "no",
    "not",
    "never",
    "none",
    "neither",
    "nor",
    "cannot",
    "can",
    "could",
    "would",
    "should",
    "why",
    "how",
    "what",
    "where",
    "when",
    "who",
}


@dataclass
class PreprocessedText:
    """Output of spaCy NLP preprocessing on a user message."""

    original: str
    normalized: str
    tokens: list[str]
    lemmas: list[str]
    filtered_lemmas: list[str]
    uppercase_ratio: float
    exclamation_count: int


class NLPPreprocessor:
    """Wraps spaCy pipeline for tokenization, lemmatization, and stop-word removal."""

    def __init__(self, model_name: str = "en_core_web_sm") -> None:
        self.model_name = model_name
        self._nlp: Language = self._load_spacy(model_name)

    @staticmethod
    def _load_spacy(model_name: str) -> Language:
        try:
            nlp = spacy.load(model_name, disable=["ner", "parser"])
            logger.info("Loaded spaCy model '%s'.", model_name)
            return nlp
        except OSError:
            logger.warning(
                "spaCy model '%s' not found; falling back to spacy.blank('en').",
                model_name,
            )
            return spacy.blank("en")

    def preprocess(self, text: str) -> PreprocessedText:
        """Tokenize, lemmatize, and remove non-essential stop words from user text."""
        raw = text or ""
        normalized = re.sub(r"\s+", " ", raw).strip().lower()

        alpha_chars = [ch for ch in raw if ch.isalpha()]
        upper_chars = [ch for ch in alpha_chars if ch.isupper()]
        uppercase_ratio = (len(upper_chars) / len(alpha_chars)) if len(alpha_chars) >= 6 else 0.0
        exclamation_count = raw.count("!")

        doc = self._nlp(raw.strip())
        tokens: list[str] = []
        lemmas: list[str] = []
        filtered_lemmas: list[str] = []

        for tok in doc:
            if tok.is_space or tok.is_punct:
                continue
            tok_lower = tok.text.lower()
            lemma_lower = (tok.lemma_ if tok.lemma_ and tok.lemma_ != "-PRON-" else tok.text).lower()

            tokens.append(tok_lower)
            lemmas.append(lemma_lower)

            is_stop = tok.is_stop and tok_lower not in _PRESERVED_STOPWORDS
            if not is_stop:
                filtered_lemmas.append(lemma_lower)

        return PreprocessedText(
            original=raw,
            normalized=normalized,
            tokens=tokens,
            lemmas=lemmas,
            filtered_lemmas=filtered_lemmas,
            uppercase_ratio=round(uppercase_ratio, 3),
            exclamation_count=exclamation_count,
        )

