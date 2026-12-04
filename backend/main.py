"""FastAPI application entry point, lifespan initialization, middleware, and static UI serving."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import sessionmaker

from backend.config import BASE_DIR, Settings, get_settings
from backend.database import SessionLocal, create_db_engine, get_db, init_db
from backend.nlp.intent_classifier import IntentClassifier
from backend.nlp.preprocessor import NLPPreprocessor
from backend.rag.loader import sync_markdown_to_db
from backend.rag.retriever import RAGRetriever
from backend.rag.vector_store import VectorStore
from backend.routers import admin as admin_router
from backend.routers import chat as chat_router
from backend.routers import feedback as feedback_router
from backend.services.auth_service import ensure_default_admin
from backend.services.cache_service import TTLCache
from backend.services.escalation_service import EscalationService
from backend.services.kb_service import KnowledgeBaseService
from backend.services.llm_service import GeminiService
from backend.utils.logger import get_logger
from backend.utils.security import SlidingWindowRateLimiter

logger = get_logger(__name__)
FRONTEND_DIR = BASE_DIR / "frontend"


def create_app(
    settings_override: Settings | None = None,
    vector_store_override: VectorStore | None = None,
    llm_service_override: GeminiService | None = None,
) -> FastAPI:
    """Application factory supporting both production startup and isolated pytest runs."""
    settings = settings_override or get_settings()
    settings.ensure_directories()

    # Configure DB engine/sessionmaker per app instance when overridden (e.g., tests)
    if settings_override is not None:
        app_engine = create_db_engine(settings.DATABASE_URL)
        app_session_factory = sessionmaker(autocommit=False, autoflush=False, bind=app_engine)
    else:
        app_engine = None
        app_session_factory = SessionLocal

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        logger.info("Starting %s (%s)...", settings.APP_NAME, settings.APP_ENV)
        init_db(target_engine=app_engine)

        db = app_session_factory()
        try:
            ensure_default_admin(db=db, settings=settings)
            sync_markdown_to_db(db=db, kb_dir=settings.KNOWLEDGE_BASE_DIR)

            preprocessor = NLPPreprocessor()
            intent_classifier = IntentClassifier(preprocessor=preprocessor)
            cache = TTLCache(max_size=settings.CACHE_MAX_SIZE, ttl_seconds=settings.CACHE_TTL_SECONDS)

            vector_store = vector_store_override or VectorStore(
                persist_dir=settings.CHROMA_PERSIST_DIR,
                collection_name=settings.CHROMA_COLLECTION_NAME,
                embedding_model_name=settings.EMBEDDING_MODEL,
                chunk_size=settings.RAG_CHUNK_SIZE,
                chunk_overlap=settings.RAG_CHUNK_OVERLAP,
            )
            kb_service = KnowledgeBaseService(
                vector_store=vector_store,
                kb_dir=settings.KNOWLEDGE_BASE_DIR,
                cache=cache,
            )
            if vector_store.count() == 0:
                kb_service.sync_vector_store_from_db(db=db)

            retriever = RAGRetriever(vector_store=vector_store, top_k=settings.RAG_TOP_K)
            llm_service = llm_service_override or GeminiService(
                api_key=settings.GEMINI_API_KEY,
                model_name=settings.GEMINI_MODEL,
                timeout_seconds=settings.LLM_TIMEOUT_SECONDS,
            )
            escalation_service = EscalationService(
                confidence_threshold=settings.ESCALATION_CONFIDENCE_THRESHOLD
            )
            rate_limiter = SlidingWindowRateLimiter(
                max_requests=settings.RATE_LIMIT_PER_MINUTE,
                window_seconds=60,
            )

            app.state.settings = settings
            app.state.intent_classifier = intent_classifier
            app.state.vector_store = vector_store
            app.state.retriever = retriever
            app.state.kb_service = kb_service
            app.state.llm_service = llm_service
            app.state.escalation_service = escalation_service
            app.state.cache = cache
            app.state.rate_limiter = rate_limiter
        finally:
            db.close()

        logger.info("SmartAssist startup complete (indexed chunks: %d).", app.state.vector_store.count())
        yield
        if app_engine is not None:
            app_engine.dispose()

    app = FastAPI(
        title="SmartAssist API",
        description="AI-Powered Customer Support Chatbot with RAG, NLP Intent Detection, and Human Escalation",
        version="1.0.0",
        lifespan=lifespan,
    )

    if settings_override is not None:
        def _override_get_db():
            db = app_session_factory()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = _override_get_db
        app.dependency_overrides[get_settings] = lambda: settings

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def rate_limit_middleware(request: Request, call_next):
        protected_paths = ("/chat", "/feedback", "/admin/login")
        if request.method == "POST" and any(request.url.path.startswith(p) for p in protected_paths):
            limiter = getattr(request.app.state, "rate_limiter", None)
            if limiter is not None:
                client_ip = request.client.host if request.client else "unknown"
                allowed, retry_after = limiter.check(f"{client_ip}:{request.url.path}")
                if not allowed:
                    return JSONResponse(
                        status_code=429,
                        content={"detail": "Rate limit exceeded. Please wait before sending more requests."},
                        headers={"Retry-After": str(retry_after)},
                    )
        return await call_next(request)

    @app.get("/health", tags=["System"])
    def health_check(request: Request) -> dict:
        """Liveness and readiness probe for deployment monitoring."""
        store = getattr(request.app.state, "vector_store", None)
        llm = getattr(request.app.state, "llm_service", None)
        return {
            "status": "ok",
            "app": settings.APP_NAME,
            "indexed_chunks": store.count() if store else 0,
            "gemini_configured": llm.is_configured if llm else False,
        }

    app.include_router(chat_router.router)
    app.include_router(feedback_router.router)
    app.include_router(admin_router.router)

    # Serve frontend static CSS/JS and HTML views
    if (FRONTEND_DIR / "css").exists():
        app.mount("/css", StaticFiles(directory=str(FRONTEND_DIR / "css")), name="css")
    if (FRONTEND_DIR / "js").exists():
        app.mount("/js", StaticFiles(directory=str(FRONTEND_DIR / "js")), name="js")

    def _serve_html(filename: str):
        path = FRONTEND_DIR / filename
        if not path.exists():
            return JSONResponse(status_code=404, content={"detail": f"Frontend page {filename} not found yet."})
        return FileResponse(str(path))

    @app.get("/", include_in_schema=False)
    def serve_root_chat():
        return _serve_html("chat.html")

    @app.get("/chat.html", include_in_schema=False)
    def serve_chat_html():
        return _serve_html("chat.html")

    @app.get("/admin.html", include_in_schema=False)
    def serve_admin_html():
        return _serve_html("admin.html")

    return app


app = create_app()

