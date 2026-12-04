"""Module 2 tests: knowledge base loading, chunking, ChromaDB indexing, and RAG retrieval."""

import hashlib
import math
from pathlib import Path

from backend.config import BASE_DIR
from backend.models.db_models import KnowledgeArticle
from backend.rag.chunker import chunk_markdown
from backend.rag.loader import load_markdown_directory, sync_markdown_to_db
from backend.rag.retriever import RAGRetriever
from backend.rag.vector_store import VectorStore


class DeterministicTestEmbedder:
    """Fast bag-of-characters/words deterministic embedder for isolated unit tests."""

    DIM = 64

    def encode(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            vec = [0.0] * self.DIM
            tokens = [t.strip(".,?!:;()[]\"'").lower() for t in text.split() if t.strip()]
            for tok in tokens:
                digest = hashlib.sha256(tok.encode("utf-8")).digest()
                idx = digest[0] % self.DIM
                sign = 1.0 if digest[1] % 2 == 0 else -1.0
                vec[idx] += sign
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            vectors.append([v / norm for v in vec])
        return vectors


def test_knowledge_base_has_at_least_30_articles():
    """Verify at least 30 Markdown FAQ articles exist across categories."""
    kb_dir = BASE_DIR / "knowledge_base"
    articles = load_markdown_directory(kb_dir)
    assert len(articles) >= 30
    categories = {a.category for a in articles}
    assert {"account", "billing", "technical", "general"}.issubset(categories)


def test_sync_markdown_to_db_is_idempotent(db_session):
    """Seeding KB articles into SQLite inserts once and preserves admin edits."""
    kb_dir = BASE_DIR / "knowledge_base"
    inserted_first = sync_markdown_to_db(db_session, kb_dir)
    assert inserted_first >= 30

    sample = db_session.query(KnowledgeArticle).first()
    sample.title = "Custom Edited Title"
    db_session.commit()

    inserted_second = sync_markdown_to_db(db_session, kb_dir)
    assert inserted_second == 0
    db_session.refresh(sample)
    assert sample.title == "Custom Edited Title"


def test_chunk_markdown_preserves_sections():
    """Verify heading-aware chunking creates contextual chunks."""
    md = (
        "# Password Reset\n\nIntro paragraph.\n\n"
        "## Forgotten Password\n\nClick Forgot Password and enter your email.\n\n"
        "## Troubleshooting\n\nCheck your spam folder."
    )
    chunks = chunk_markdown(
        slug="account-password-reset",
        title="Password Reset",
        category="account",
        content=md,
        chunk_size=120,
        chunk_overlap=20,
    )
    assert len(chunks) >= 3
    assert all(c.article_slug == "account-password-reset" for c in chunks)
    assert any("Forgotten Password" in c.text for c in chunks)


def test_vector_store_dynamic_index_retrieve_and_delete(tmp_path: Path):
    """Verify ChromaDB indexing, retrieval ranking, dynamic update, and deletion."""
    store = VectorStore(
        persist_dir=tmp_path / "chroma",
        collection_name="test_kb",
        embedding_backend=DeterministicTestEmbedder(),
    )
    articles = [
        {
            "slug": "account-password-reset",
            "title": "How to Reset Your Password",
            "category": "account",
            "content": "# Password Reset\nClick Forgot Password on the login page to reset your password via email.",
            "is_active": True,
        },
        {
            "slug": "billing-refund-policy",
            "title": "Refund Policy",
            "category": "billing",
            "content": "# Refund Policy\nFirst-time Growth subscribers get a 14-day money-back refund guarantee.",
            "is_active": True,
        },
    ]
    total_chunks = store.rebuild_index(articles)
    assert total_chunks >= 2

    retriever = RAGRetriever(vector_store=store, top_k=2)
    res = retriever.retrieve("reset my password login forgot password")
    assert res.chunks
    assert res.chunks[0].slug == "account-password-reset"
    assert res.top_score > 0.2

    # Dynamic update: add new article without rebuilding whole store
    store.index_article(
        slug="technical-rate-limits",
        title="API Rate Limits",
        category="technical",
        content="# Rate Limits\nDefault chat API rate limit is 30 requests per minute.",
        is_active=True,
    )
    res_new = retriever.retrieve("chat api rate limit 30 requests")
    assert res_new.chunks[0].slug == "technical-rate-limits"

    # Dynamic delete
    store.delete_article("technical-rate-limits")
    remaining_slugs = {c.slug for c in retriever.retrieve("chat api rate limit", top_k=5).chunks}
    assert "technical-rate-limits" not in remaining_slugs

