"""Module 7 tests: chat flow, RAG grounding, conversation memory, escalations, and LLM failure fallbacks."""

import asyncio
from pathlib import Path

from fastapi.testclient import TestClient

from backend.config import BASE_DIR, Settings
from backend.main import create_app
from backend.rag.retriever import RetrievalResult
from backend.rag.vector_store import VectorStore
from backend.services.llm_service import GeminiService, LLMResponse
from tests.test_rag import DeterministicTestEmbedder


class FakeSuccessLLM(GeminiService):
    """Deterministic test LLM that echoes retrieved context and records received history."""

    def __init__(self) -> None:
        super().__init__(api_key="", model_name="fake-test", timeout_seconds=5.0)
        self.calls: list[dict] = []

    @property
    def is_configured(self) -> bool:
        return True

    async def generate_response(
        self,
        user_query: str,
        intent: str,
        history: list[dict[str, str]],
        retrieval: RetrievalResult,
        is_frustrated: bool = False,
    ) -> LLMResponse:
        self.calls.append(
            {
                "query": user_query,
                "intent": intent,
                "history": history,
                "top_score": retrieval.top_score,
            }
        )
        top_title = retrieval.chunks[0].title if retrieval.chunks else "No Source"
        return LLMResponse(
            text=f"[Grounded in {top_title}] Here are the steps for: {user_query}",
            used_fallback=False,
            unable_to_resolve=False,
        )


def _make_test_app(tmp_path: Path, llm_override=None, confidence_threshold: float = 0.25):
    settings = Settings(
        _env_file=None,
        DATABASE_URL=f"sqlite:///{(tmp_path / 'api_test.db').as_posix()}",
        CHROMA_PERSIST_DIR=str(tmp_path / "chroma_db"),
        KNOWLEDGE_BASE_DIR=str(BASE_DIR / "knowledge_base"),
        ESCALATION_CONFIDENCE_THRESHOLD=confidence_threshold,
        MEMORY_WINDOW_SIZE=4,
        RATE_LIMIT_PER_MINUTE=100,
        ADMIN_USERNAME="admin",
        ADMIN_PASSWORD="TestAdminPassword123!",
        JWT_SECRET_KEY="test-jwt-secret-key-at-least-32-bytes-long",
    )
    store = VectorStore(
        persist_dir=tmp_path / "chroma_db",
        collection_name="test_smartassist",
        embedding_backend=DeterministicTestEmbedder(),
    )
    app = create_app(
        settings_override=settings,
        vector_store_override=store,
        llm_service_override=llm_override or FakeSuccessLLM(),
    )
    return app


def test_greeting_fast_path_and_history_persistence(tmp_path: Path):
    """Greetings respond quickly without escalation and persist to SQLite history."""
    fake_llm = FakeSuccessLLM()
    app = _make_test_app(tmp_path, llm_override=fake_llm)

    with TestClient(app) as client:
        res = client.post("/chat", json={"message": "Hello!"})
        assert res.status_code == 200
        data = res.json()
        assert data["intent"] == "greeting"
        assert data["escalated"] is False
        assert "SmartAssist" in data["reply"]
        assert len(fake_llm.calls) == 0  # Fast-pathed past LLM

        hist = client.get(f"/history?session_id={data['session_id']}")
        assert hist.status_code == 200
        assert len(hist.json()["messages"]) == 2


def test_faq_query_rag_grounding_and_cache(tmp_path: Path):
    """Valid FAQ retrieves KB sources, calls LLM once, and caches repeat queries."""
    fake_llm = FakeSuccessLLM()
    app = _make_test_app(tmp_path, llm_override=fake_llm, confidence_threshold=0.15)

    with TestClient(app) as client:
        r1 = client.post("/chat", json={"message": "How do I reset my forgotten password?"})
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["intent"] == "account_query"
        assert d1["cached"] is False
        assert len(d1["sources"]) >= 1
        assert len(fake_llm.calls) == 1

        # Exact same query in a fresh session hits TTL cache
        r2 = client.post("/chat", json={"message": "How do I reset my forgotten password?"})
        assert r2.status_code == 200
        d2 = r2.json()
        assert d2["cached"] is True
        assert len(fake_llm.calls) == 1


def test_conversation_memory_sliding_window_and_clear(tmp_path: Path):
    """Multi-turn chat passes sliding window to LLM and DELETE /history clears session."""
    fake_llm = FakeSuccessLLM()
    app = _make_test_app(tmp_path, llm_override=fake_llm, confidence_threshold=0.15)

    with TestClient(app) as client:
        r1 = client.post("/chat", json={"message": "How do I reset my password?"})
        sid = r1.json()["session_id"]

        r2 = client.post(
            "/chat",
            json={"session_id": sid, "message": "What about two-factor authentication backup codes?"},
        )
        assert r2.status_code == 200
        assert len(fake_llm.calls) == 2
        # Second turn should receive the first user+assistant exchange in sliding window
        assert len(fake_llm.calls[1]["history"]) == 2

        sessions_res = client.get("/history/sessions")
        assert sessions_res.status_code == 200
        assert any(s["session_id"] == sid for s in sessions_res.json())

        del_res = client.delete(f"/history?session_id={sid}")
        assert del_res.status_code == 200
        assert client.get(f"/history?session_id={sid}").status_code == 404


def test_escalation_explicit_frustration_and_irrelevant_query(tmp_path: Path):
    """Explicit human requests, frustrated complaints, and off-topic low-confidence queries escalate."""
    app = _make_test_app(tmp_path, confidence_threshold=0.45)

    with TestClient(app) as client:
        # 1. Explicit human agent request
        r_exp = client.post("/chat", json={"message": "Please connect me to a human agent."})
        assert r_exp.status_code == 200
        assert r_exp.json()["escalated"] is True
        assert r_exp.json()["escalation_ticket_id"].startswith("ESC-")
        assert "not been connected automatically" in r_exp.json()["reply"].lower()

        # 2. Frustrated complaint
        r_frust = client.post(
            "/chat",
            json={"message": "THIS SERVICE IS TERRIBLE AND COMPLETELY BROKEN!!"},
        )
        assert r_frust.status_code == 200
        assert r_frust.json()["escalated"] is True

        # 3. Irrelevant off-topic query (low retrieval confidence)
        r_irrel = client.post(
            "/chat",
            json={"message": "What is the recipe for chocolate chip pancakes?"},
        )
        assert r_irrel.status_code == 200
        assert r_irrel.json()["escalated"] is True


def test_llm_api_failure_and_timeout_fallback(tmp_path: Path):
    """Gemini timeouts or exceptions gracefully fall back without returning HTTP 500."""
    failing_llm = GeminiService(api_key="fake-key", model_name="gemini-2.5-flash", timeout_seconds=0.05)

    def _boom(_prompt: str) -> str:
        raise RuntimeError("Simulated Gemini 503 outage")

    failing_llm._call_gemini_sync = _boom
    app = _make_test_app(tmp_path, llm_override=failing_llm, confidence_threshold=0.15)

    with TestClient(app) as client:
        res = client.post("/chat", json={"message": "How do I reset my forgotten password?"})
        assert res.status_code == 200
        body = res.json()
        assert body["used_fallback"] is True
        assert len(body["reply"]) > 20

    # Also test timeout path directly
    timeout_llm = GeminiService(api_key="fake-key", model_name="gemini-2.5-flash", timeout_seconds=0.02)

    def _slow(_prompt: str) -> str:
        import time
        time.sleep(0.2)
        return "Too late"

    timeout_llm._call_gemini_sync = _slow
    app2 = _make_test_app(tmp_path / "t2", llm_override=timeout_llm, confidence_threshold=0.15)
    with TestClient(app2) as client2:
        res2 = client2.post("/chat", json={"message": "What is your refund policy?"})
        assert res2.status_code == 200
        assert res2.json()["used_fallback"] is True

