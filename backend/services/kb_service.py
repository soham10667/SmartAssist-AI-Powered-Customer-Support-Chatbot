"""Dynamic knowledge base CRUD service syncing SQLite, Markdown files, ChromaDB, and cache."""

from pathlib import Path
import re

from sqlalchemy.orm import Session

from backend.models.db_models import KnowledgeArticle
from backend.rag.vector_store import VectorStore
from backend.services.cache_service import TTLCache


def _slugify(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return cleaned or "article"


class KnowledgeBaseService:
    """Manages dynamic KB articles without requiring application redeployment."""

    def __init__(
        self,
        vector_store: VectorStore,
        kb_dir: str | Path,
        cache: TTLCache | None = None,
    ) -> None:
        self.vector_store = vector_store
        self.kb_dir = Path(kb_dir)
        self.cache = cache

    def sync_vector_store_from_db(self, db: Session) -> int:
        """Index all active KnowledgeArticle rows into ChromaDB."""
        articles = db.query(KnowledgeArticle).filter(KnowledgeArticle.is_active.is_(True)).all()
        payload = [
            {
                "slug": a.slug,
                "title": a.title,
                "category": a.category,
                "content": a.content,
                "is_active": a.is_active,
            }
            for a in articles
        ]
        return self.vector_store.rebuild_index(payload)

    @staticmethod
    def list_articles(db: Session, category: str | None = None) -> list[KnowledgeArticle]:
        """List knowledge base articles optionally filtered by category."""
        query = db.query(KnowledgeArticle)
        if category:
            query = query.filter(KnowledgeArticle.category == category.lower())
        return query.order_by(KnowledgeArticle.updated_at.desc()).all()

    @staticmethod
    def get_article(db: Session, article_id: int) -> KnowledgeArticle | None:
        """Fetch a single KB article by primary ID."""
        return db.query(KnowledgeArticle).filter(KnowledgeArticle.id == article_id).first()

    def _write_markdown_file(self, article: KnowledgeArticle) -> str:
        cat_dir = self.kb_dir / _slugify(article.category)
        cat_dir.mkdir(parents=True, exist_ok=True)
        filename = f"{_slugify(article.slug)}.md"
        file_path = cat_dir / filename
        frontmatter = (
            f"---\n"
            f"title: {article.title}\n"
            f"category: {article.category}\n"
            f"tags: {article.tags}\n"
            f"---\n\n"
        )
        file_path.write_text(frontmatter + article.content.strip() + "\n", encoding="utf-8")
        return str(file_path)

    def create_article(
        self,
        db: Session,
        title: str,
        category: str,
        content: str,
        tags: str = "",
        is_active: bool = True,
    ) -> KnowledgeArticle:
        """Create a new KB article in SQLite, persist Markdown, and index into ChromaDB."""
        norm_category = _slugify(category)
        base_slug = f"{norm_category}-{_slugify(title)}"
        slug = base_slug
        counter = 2
        while db.query(KnowledgeArticle).filter(KnowledgeArticle.slug == slug).first() is not None:
            slug = f"{base_slug}-{counter}"
            counter += 1

        article = KnowledgeArticle(
            slug=slug,
            title=title.strip(),
            category=norm_category,
            content=content.strip(),
            tags=tags.strip(),
            is_active=is_active,
        )
        article.file_path = self._write_markdown_file(article)
        db.add(article)
        db.commit()
        db.refresh(article)

        self.vector_store.index_article(
            slug=article.slug,
            title=article.title,
            category=article.category,
            content=article.content,
            is_active=article.is_active,
        )
        if self.cache is not None:
            self.cache.clear()
        return article

    def update_article(
        self,
        db: Session,
        article: KnowledgeArticle,
        title: str | None = None,
        category: str | None = None,
        content: str | None = None,
        tags: str | None = None,
        is_active: bool | None = None,
    ) -> KnowledgeArticle:
        """Update an existing KB article and immediately re-sync ChromaDB and cache."""
        if title is not None:
            article.title = title.strip()
        if category is not None:
            article.category = _slugify(category)
        if content is not None:
            article.content = content.strip()
        if tags is not None:
            article.tags = tags.strip()
        if is_active is not None:
            article.is_active = is_active

        article.file_path = self._write_markdown_file(article)
        db.commit()
        db.refresh(article)

        self.vector_store.index_article(
            slug=article.slug,
            title=article.title,
            category=article.category,
            content=article.content,
            is_active=article.is_active,
        )
        if self.cache is not None:
            self.cache.clear()
        return article

    def delete_article(self, db: Session, article: KnowledgeArticle) -> None:
        """Delete a KB article from SQLite, ChromaDB, and optionally remove its managed file."""
        slug = article.slug
        file_path = article.file_path
        db.delete(article)
        db.commit()

        self.vector_store.delete_article(slug)
        if file_path:
            p = Path(file_path)
            if p.exists() and self.kb_dir.resolve() in p.resolve().parents:
                p.unlink(missing_ok=True)
        if self.cache is not None:
            self.cache.clear()

