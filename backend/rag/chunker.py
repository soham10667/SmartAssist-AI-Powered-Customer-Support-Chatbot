"""Heading-aware Markdown text chunker for RAG indexing."""

from dataclasses import dataclass
import re


@dataclass
class TextChunk:
    """A single chunk extracted from a knowledge base article."""

    chunk_id: str
    article_slug: str
    title: str
    category: str
    section: str
    text: str
    chunk_index: int


_HEADING_RE = re.compile(r"^(#{1,3})\s+(.+)$", re.MULTILINE)


def _split_long_text(text: str, chunk_size: int, chunk_overlap: int) -> list[str]:
    """Split text along paragraph/sentence boundaries while respecting chunk_size and overlap."""
    cleaned = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(cleaned) <= chunk_size:
        return [cleaned] if cleaned else []

    paragraphs = [p.strip() for p in cleaned.split("\n\n") if p.strip()]
    chunks: list[str] = []
    current = ""

    for para in paragraphs:
        if len(current) + len(para) + 2 <= chunk_size:
            current = f"{current}\n\n{para}".strip() if current else para
            continue

        if current:
            chunks.append(current)
            tail = current[-chunk_overlap:].strip() if chunk_overlap > 0 else ""
            current = f"{tail}\n\n{para}".strip() if tail and len(tail) + len(para) + 2 <= chunk_size else ""

        if not current:
            if len(para) <= chunk_size:
                current = para
            else:
                # Hard-split oversized paragraph by words
                words = para.split()
                buf = ""
                for word in words:
                    if len(buf) + len(word) + 1 <= chunk_size:
                        buf = f"{buf} {word}".strip()
                    else:
                        if buf:
                            chunks.append(buf)
                        overlap_words = buf.split()[-max(1, chunk_overlap // 6):] if chunk_overlap > 0 else []
                        buf = " ".join([*overlap_words, word]).strip()
                if buf:
                    current = buf

    if current:
        chunks.append(current)

    return chunks


def chunk_markdown(
    slug: str,
    title: str,
    category: str,
    content: str,
    chunk_size: int = 450,
    chunk_overlap: int = 60,
) -> list[TextChunk]:
    """Split a Markdown article into section-aware semantic chunks."""
    matches = list(_HEADING_RE.finditer(content))
    sections: list[tuple[str, str]] = []

    if not matches:
        sections.append((title, content.strip()))
    else:
        if matches[0].start() > 0:
            preamble = content[: matches[0].start()].strip()
            if preamble:
                sections.append((title, preamble))

        for idx, match in enumerate(matches):
            heading = match.group(2).strip()
            start = match.end()
            end = matches[idx + 1].start() if idx + 1 < len(matches) else len(content)
            body = content[start:end].strip()
            if body:
                sections.append((heading, body))

    results: list[TextChunk] = []
    chunk_idx = 0
    for section_title, section_body in sections:
        sub_chunks = _split_long_text(section_body, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        for piece in sub_chunks:
            # Prefix title and section so embeddings carry full topical context
            enriched = f"{title} — {section_title}\n{piece}" if section_title != title else f"{title}\n{piece}"
            results.append(
                TextChunk(
                    chunk_id=f"{slug}::chunk_{chunk_idx}",
                    article_slug=slug,
                    title=title,
                    category=category,
                    section=section_title,
                    text=enriched,
                    chunk_index=chunk_idx,
                )
            )
            chunk_idx += 1

    return results

