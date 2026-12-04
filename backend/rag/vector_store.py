"""ChromaDB vector store backed by SentenceTransformers (all-MiniLM-L6-v2)."""

from pathlib import Path
from typing import Protocol

import chromadb
from chromadb.config import Settings as ChromaSettings
from sentence_transformers import SentenceTransformer

from backend.rag.chunker import TextChunk, chunk_markdown
from backend.utils.logger import get_logger

logger = get_logger(__name__)


class EmbeddingBackend(Protocol):
    """Protocol for text embedding providers (supports real model or lightweight test stubs)."""

    def encode(self, texts: list[str]) -> list[list[float]]:
        """Encode a batch of strings into normalized float vectors."""


class SentenceTransformerBackend:
    """SentenceTransformers wrapper for all-MiniLM-L6-v2."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2") -> None:
        logger.info("Loading embedding model '%s'...", model_name)
        self._model = SentenceTransformer(model_name)
        logger.info("Embedding model '%s' loaded.", model_name)

    def encode(self, texts: list[str]) -> list[list[float]]:
        vectors = self._model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return vectors.tolist()


class VectorStore:
    """Manages ChromaDB persistent storage, chunk indexing, and cosine similarity search."""

    def __init__(
        self,
        persist_dir: str | Path,
        collection_name: str = "smartassist_kb",
        embedding_model_name: str = "all-MiniLM-L6-v2",
        chunk_size: int = 450,
        chunk_overlap: int = 60,
        embedding_backend: EmbeddingBackend | None = None,
    ) -> None:
        self.persist_dir = str(persist_dir)
        self.collection_name = collection_name
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

        Path(self.persist_dir).mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(
            path=self.persist_dir,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self._collection = self._client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )
        self._embedder = embedding_backend or SentenceTransformerBackend(embedding_model_name)

    def count(self) -> int:
        """Return total number of indexed chunks in the collection."""
        return self._collection.count()

    def upsert_chunks(self, chunks: list[TextChunk]) -> int:
        """Embed and upsert a list of TextChunk items into ChromaDB."""
        if not chunks:
            return 0
        texts = [c.text for c in chunks]
        embeddings = self._embedder.encode(texts)
        self._collection.upsert(
            ids=[c.chunk_id for c in chunks],
            documents=texts,
            embeddings=embeddings,
            metadatas=[
                {
                    "slug": c.article_slug,
                    "title": c.title,
                    "category": c.category,
                    "section": c.section,
                    "chunk_index": c.chunk_index,
                }
                for c in chunks
            ],
        )
        return len(chunks)

    def index_article(self, slug: str, title: str, category: str, content: str, is_active: bool = True) -> int:
        """Re-index a single knowledge base article (deletes old chunks first)."""
        self.delete_article(slug)
        if not is_active:
            return 0
        chunks = chunk_markdown(
            slug=slug,
            title=title,
            category=category,
            content=content,
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap,
        )
        return self.upsert_chunks(chunks)

    def delete_article(self, slug: str) -> None:
        """Remove all vector chunks belonging to an article slug."""
        self._collection.delete(where={"slug": slug})

    def rebuild_index(self, articles: list[dict]) -> int:
        """Clear and re-index all active articles cleanly."""
        self._client.delete_collection(name=self.collection_name)
        self._collection = self._client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )
        all_chunks: list[TextChunk] = []
        for art in articles:
            if not art.get("is_active", True):
                continue
            all_chunks.extend(
                chunk_markdown(
                    slug=art["slug"],
                    title=art["title"],
                    category=art["category"],
                    content=art["content"],
                    chunk_size=self.chunk_size,
                    chunk_overlap=self.chunk_overlap,
                )
            )
        indexed = self.upsert_chunks(all_chunks)
        logger.info("Rebuilt ChromaDB index with %d chunks across %d articles.", indexed, len(articles))
        return indexed

    def similarity_search(self, query: str, top_k: int = 4) -> list[dict]:
        """Return top-k matching chunks with normalized cosine similarity scores [0.0, 1.0]."""
        total = self.count()
        if total == 0 or not query.strip():
            return []

        n_results = min(top_k, total)
        query_vector = self._embedder.encode([query])[0]
        raw = self._collection.query(
            query_embeddings=[query_vector],
            n_results=n_results,
            include=["documents", "metadatas", "distances"],
        )

        docs = raw.get("documents", [[]])[0]
        metas = raw.get("metadatas", [[]])[0]
        dists = raw.get("distances", [[]])[0]

        results: list[dict] = []
        for doc, meta, dist in zip(docs, metas, dists):
            # Chroma cosine distance is in [0, 2]; similarity = 1 - distance
            score = max(0.0, min(1.0, 1.0 - float(dist)))
            results.append(
                {
                    "text": doc,
                    "slug": meta.get("slug", ""),
                    "title": meta.get("title", ""),
                    "category": meta.get("category", "general"),
                    "section": meta.get("section", ""),
                    "score": round(score, 4),
                }
            )
        return results

