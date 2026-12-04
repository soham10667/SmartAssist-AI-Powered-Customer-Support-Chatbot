"""High-level RAG retriever producing grounded context and confidence scores."""

from dataclasses import dataclass

from backend.rag.vector_store import VectorStore


@dataclass
class RetrievedChunk:
    """Single retrieved knowledge chunk with provenance."""

    slug: str
    title: str
    category: str
    section: str
    text: str
    score: float


@dataclass
class RetrievalResult:
    """Structured output of a knowledge base retrieval query."""

    chunks: list[RetrievedChunk]
    top_score: float
    context_text: str
    sources: list[dict[str, str]]


class RAGRetriever:
    """Queries the VectorStore and formats context for LLM grounding."""

    def __init__(self, vector_store: VectorStore, top_k: int = 4) -> None:
        self.vector_store = vector_store
        self.top_k = top_k

    def retrieve(self, query: str, top_k: int | None = None) -> RetrievalResult:
        """Retrieve relevant knowledge chunks and compute top similarity confidence."""
        raw_matches = self.vector_store.similarity_search(query=query, top_k=top_k or self.top_k)
        chunks = [
            RetrievedChunk(
                slug=m["slug"],
                title=m["title"],
                category=m["category"],
                section=m["section"],
                text=m["text"],
                score=m["score"],
            )
            for m in raw_matches
        ]

        top_score = chunks[0].score if chunks else 0.0

        seen_slugs: set[str] = set()
        sources: list[dict[str, str]] = []
        context_blocks: list[str] = []

        for idx, chunk in enumerate(chunks, start=1):
            context_blocks.append(
                f"[Source {idx}: {chunk.title} | Category: {chunk.category} | Relevance: {chunk.score:.2f}]\n{chunk.text}"
            )
            if chunk.slug and chunk.slug not in seen_slugs:
                seen_slugs.add(chunk.slug)
                sources.append(
                    {
                        "slug": chunk.slug,
                        "title": chunk.title,
                        "category": chunk.category,
                    }
                )

        return RetrievalResult(
            chunks=chunks,
            top_score=top_score,
            context_text="\n\n---\n\n".join(context_blocks),
            sources=sources,
        )

