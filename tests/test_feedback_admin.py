"""Module 7 tests: feedback persistence, admin authentication, RBAC, live KB CRUD, analytics, and escalations."""

from pathlib import Path

from fastapi.testclient import TestClient

from backend.config import BASE_DIR, Settings
from backend.main import create_app
from backend.rag.vector_store import VectorStore
from backend.services.auth_service import create_access_token
from tests.test_chat_and_memory import FakeSuccessLLM
from tests.test_rag import DeterministicTestEmbedder


def _build_admin_test_app(tmp_path: Path):
    settings = Settings(
        _env_file=None,
        DATABASE_URL=f"sqlite:///{(tmp_path / 'admin_test.db').as_posix()}",
        CHROMA_PERSIST_DIR=str(tmp_path / "chroma_db"),
        KNOWLEDGE_BASE_DIR=str(tmp_path / "kb"),
        ESCALATION_CONFIDENCE_THRESHOLD=0.30,
        RATE_LIMIT_PER_MINUTE=100,
        ADMIN_USERNAME="admin",
        ADMIN_PASSWORD="StrongAdminPassword99!",
        JWT_SECRET_KEY="test-jwt-secret-key-at-least-32-bytes-long",
    )
    # Copy a few real KB files into tmp_path/kb so delete/edit tests never mutate repo files
    kb_dest = tmp_path / "kb" / "account"
    kb_dest.mkdir(parents=True, exist_ok=True)
    src_file = BASE_DIR / "knowledge_base" / "account" / "password-reset.md"
    (kb_dest / "password-reset.md").write_text(src_file.read_text(encoding="utf-8"), encoding="utf-8")

    store = VectorStore(
        persist_dir=tmp_path / "chroma_db",
        collection_name="test_admin_kb",
        embedding_backend=DeterministicTestEmbedder(),
    )
    app = create_app(
        settings_override=settings,
        vector_store_override=store,
        llm_service_override=FakeSuccessLLM(),
    )
    return app, settings


def test_feedback_submission_and_admin_auth_guards(tmp_path: Path):
    """Verify feedback storage and strict 401/403 protection on admin endpoints."""
    app, settings = _build_admin_test_app(tmp_path)

    with TestClient(app) as client:
        # Root URL serves the chatbot UI directly (no landing page)
        root_res = client.get("/")
        assert root_res.status_code == 200
        assert "SmartAssist Support" in root_res.text

        # Unauthenticated admin requests must fail with 401
        assert client.get("/admin/analytics").status_code == 401
        assert client.get("/admin/knowledge").status_code == 401
        assert client.get("/admin/escalations").status_code == 401
        assert client.get("/admin/analytics", headers={"X-Admin-Key": "wrong-key"}).status_code == 401

        # Valid X-Admin-Key header works cleanly
        key_res = client.get(
            "/admin/analytics",
            headers={"X-Admin-Key": "StrongAdminPassword99!"},
        )
        assert key_res.status_code == 200

        # Non-admin role JWT must fail with 403
        viewer_token, _ = create_access_token(username="viewer", role="viewer", settings=settings)
        assert (
            client.get("/admin/analytics", headers={"Authorization": f"Bearer {viewer_token}"}).status_code
            == 403
        )

        # Wrong password rejected
        bad_login = client.post("/admin/login", json={"username": "admin", "password": "wrong"})
        assert bad_login.status_code == 401

        # Valid login succeeds
        login_res = client.post(
            "/admin/login",
            json={"username": "admin", "password": "StrongAdminPassword99!"},
        )
        assert login_res.status_code == 200
        token = login_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Chat + Feedback
        chat_res = client.post("/chat", json={"message": "How do I reset my password?"})
        chat_data = chat_res.json()
        fb_res = client.post(
            "/feedback",
            json={
                "conversation_id": chat_data["session_id"],
                "message_id": chat_data["message_id"],
                "rating": "up",
                "comment": "Clear steps!",
            },
        )
        assert fb_res.status_code == 201
        assert fb_res.json()["rating"] == "up"

        # Analytics reflects query & feedback
        analytics = client.get("/admin/analytics", headers=headers).json()
        assert analytics["total_conversations"] >= 1
        assert analytics["total_queries"] >= 1
        assert analytics["feedback_up"] == 1
        assert analytics["satisfaction_rate"] == 100.0


def test_admin_dynamic_kb_crud_and_escalation_workflow(tmp_path: Path):
    """Verify dynamic KB add/edit/delete updates ChromaDB and escalation status updates work."""
    app, _ = _build_admin_test_app(tmp_path)

    with TestClient(app) as client:
        token = client.post(
            "/admin/login",
            json={"username": "admin", "password": "StrongAdminPassword99!"},
        ).json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Create article dynamically
        create_res = client.post(
            "/admin/knowledge",
            headers=headers,
            json={
                "title": "Enterprise Audit Logs Guide",
                "category": "technical",
                "tags": "audit,logs,compliance",
                "content": "# Enterprise Audit Logs\nAudit logs track every admin action for 365 days.",
                "is_active": True,
            },
        )
        assert create_res.status_code == 201
        article_id = create_res.json()["id"]

        # Update article
        upd_res = client.put(
            f"/admin/knowledge/{article_id}",
            headers=headers,
            json={"title": "Enterprise Audit Logs Updated", "tags": "audit,compliance"},
        )
        assert upd_res.status_code == 200
        assert upd_res.json()["title"] == "Enterprise Audit Logs Updated"

        # Delete article
        del_res = client.delete(f"/admin/knowledge/{article_id}", headers=headers)
        assert del_res.status_code == 200

        # Escalation workflow
        esc_chat = client.post("/chat", json={"message": "Connect me to a human representative now."})
        ticket_id = esc_chat.json()["escalation_ticket_id"]
        assert ticket_id is not None

        esc_list = client.get("/admin/escalations", headers=headers).json()
        assert any(e["ticket_id"] == ticket_id and e["status"] == "pending" for e in esc_list)

        patch_res = client.patch(
            f"/admin/escalations/{ticket_id}",
            headers=headers,
            json={"status": "resolved", "admin_notes": "Followed up via email."},
        )
        assert patch_res.status_code == 200
        assert patch_res.json()["status"] == "resolved"
        assert patch_res.json()["resolved_at"] is not None

