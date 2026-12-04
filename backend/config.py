"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Typed application settings for SmartAssist."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    APP_NAME: str = "SmartAssist"
    APP_ENV: str = "development"
    DEBUG: bool = True
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # Google Gemini API
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    LLM_TIMEOUT_SECONDS: float = 10.0

    # Database & Vector Store
    DATABASE_URL: str = f"sqlite:///{(BASE_DIR / 'data' / 'smartassist.db').as_posix()}"
    CHROMA_PERSIST_DIR: str = str(BASE_DIR / "data" / "chroma_db")
    CHROMA_COLLECTION_NAME: str = "smartassist_kb"
    KNOWLEDGE_BASE_DIR: str = str(BASE_DIR / "knowledge_base")

    # Embeddings & RAG
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
    RAG_TOP_K: int = 4
    RAG_CHUNK_SIZE: int = 450
    RAG_CHUNK_OVERLAP: int = 60
    ESCALATION_CONFIDENCE_THRESHOLD: float = 0.38

    # Conversation Memory & Caching
    MEMORY_WINDOW_SIZE: int = 8
    CACHE_TTL_SECONDS: int = 300
    CACHE_MAX_SIZE: int = 256

    # Security & Admin Auth
    JWT_SECRET_KEY: str = "dev-secret-change-me-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 480
    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD: str = "ChangeMe123!"
    RATE_LIMIT_PER_MINUTE: int = 30

    def ensure_directories(self) -> None:
        """Create required local storage directories if they do not exist."""
        if self.DATABASE_URL.startswith("sqlite:///"):
            db_path_str = self.DATABASE_URL.replace("sqlite:///", "", 1)
            if db_path_str != ":memory:":
                db_path = Path(db_path_str)
                if not db_path.is_absolute():
                    db_path = BASE_DIR / db_path
                db_path.parent.mkdir(parents=True, exist_ok=True)

        chroma_path = Path(self.CHROMA_PERSIST_DIR)
        if not chroma_path.is_absolute():
            chroma_path = BASE_DIR / chroma_path
        chroma_path.mkdir(parents=True, exist_ok=True)

        kb_path = Path(self.KNOWLEDGE_BASE_DIR)
        if not kb_path.is_absolute():
            kb_path = BASE_DIR / kb_path
        kb_path.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    settings = Settings()
    settings.ensure_directories()
    return settings

