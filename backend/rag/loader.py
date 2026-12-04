"""Markdown knowledge base loader and SQLite synchronization helpers."""

from dataclasses import dataclass
from pathlib import Path
import re

from sqlalchemy.orm import Session

from backend.models.db_models import KnowledgeArticle
from backend.utils.logger import get_logger

logger = get_logger(__name__)

_FRONTMATTER_RE = re.compile(r"^---\s*\r?\n(.*?)\r?\n---\s*\r?\n(.*)$", re.DOTALL)


@dataclass
class ParsedArticle:
    """In-memory representation of a parsed Markdown KB article."""

    slug: str
    title: str
    category: str
    tags: str
    content: str
    file_path: str | None = None


def _parse_frontmatter_block(raw_meta: str) -> dict[str, str]:
    """Parse simple key: value lines from Markdown frontmatter."""
    meta: dict[str, str] = {}
    for line in raw_meta.splitlines():
        if ":" not in line:
            continue
        key, val = line.split(":", 1)
        meta[key.strip().lower()] = val.strip().strip('"').strip("'")
    return meta


def parse_markdown_text(
    raw_text: str,
    default_slug: str,
    default_category: str = "general",
    file_path: str | None = None,
) -> ParsedArticle:
    """Parse raw Markdown content (with optional YAML-style frontmatter) into a ParsedArticle."""
    meta: dict[str, str] = {}
    body = raw_text.strip()

    match = _FRONTMATTER_RE.match(body)
    if match:
        meta = _parse_frontmatter_block(match.group(1))
        body = match.group(2).strip()

    title = meta.get("title", "").strip()
    if not title:
        for line in body.splitlines():
            stripped = line.strip()
            if stripped.startswith("# "):
                title = stripped[2:].strip()
                break
    if not title:
        title = default_slug.replace("-", " ").title()

    category = meta.get("category", default_category).strip().lower() or "general"
    tags = meta.get("tags", "").strip()

    return ParsedArticle(
        slug=default_slug,
        title=title,
        category=category,
        tags=tags,
        content=body,
        file_path=file_path,
    )


def load_markdown_directory(kb_dir: str | Path) -> list[ParsedArticle]:
    """Recursively load all .md articles from the knowledge base directory."""
    root = Path(kb_dir)
    if not root.exists():
        logger.warning("Knowledge base directory does not exist: %s", root)
        return []

    articles: list[ParsedArticle] = []
    for md_file in sorted(root.rglob("*.md")):
        rel_parts = md_file.relative_to(root).parts
        category_guess = rel_parts[0].lower() if len(rel_parts) > 1 else "general"
        slug = f"{category_guess}-{md_file.stem}"
        raw_text = md_file.read_text(encoding="utf-8")
        article = parse_markdown_text(
            raw_text=raw_text,
            default_slug=slug,
            default_category=category_guess,
            file_path=str(md_file),
        )
        articles.append(article)

    logger.info("Loaded %d Markdown knowledge base articles from %s", len(articles), root)
    return articles


def sync_markdown_to_db(db: Session, kb_dir: str | Path) -> int:
    """Seed SQLite knowledge_articles from Markdown files without overwriting existing DB edits."""
    parsed_articles = load_markdown_directory(kb_dir)
    existing_slugs = {
        row[0] for row in db.query(KnowledgeArticle.slug).all()
    }

    added_count = 0
    for item in parsed_articles:
        if item.slug in existing_slugs:
            continue
        db.add(
            KnowledgeArticle(
                slug=item.slug,
                title=item.title,
                category=item.category,
                content=item.content,
                tags=item.tags,
                file_path=item.file_path,
                is_active=True,
            )
        )
        added_count += 1

    if added_count:
        db.commit()
        logger.info("Seeded %d new knowledge articles into SQLite.", added_count)
    return added_count

