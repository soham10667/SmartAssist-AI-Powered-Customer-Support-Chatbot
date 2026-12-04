# SmartAssist – AI-Powered Customer Support Chatbot

**15-Day Artificial Intelligence Internship Project – Code A Nova**

SmartAssist is a production-oriented, RAG-powered customer support platform built with **FastAPI**, **spaCy**, **SentenceTransformers (`all-MiniLM-L6-v2`)**, **ChromaDB**, **Google Gemini API**, **SQLite**, and a responsive **HTML/CSS/JavaScript** SaaS interface.

## Key Features

- **Intelligent Chat Workspace:** Real-time messaging, typing indicator, suggested prompts, session history sidebar, clear/new conversation, and responsive mobile support.
- **NLP Intent & Frustration Detection:** `spaCy` preprocessing (tokenization, lemmatization, negation-preserving stop-word filtering) classifying 7 intents (`greeting`, `general_faq`, `complaint`, `technical_issue`, `account_query`, `billing_query`, `escalation_request`) plus frustration scoring.
- **Dynamic RAG Pipeline:** 32 curated Markdown FAQ articles across `account/`, `billing/`, `technical/`, and `general/`, chunked by heading, embedded with `all-MiniLM-L6-v2`, stored in ChromaDB, and dynamically updatable from the Admin Dashboard without redeployment.
- **Grounded Gemini Responses:** Uses `google-genai` with strict knowledge-base grounding, prompt-injection delimiters, async timeouts, and automatic KB-excerpt fallbacks.
- **Conversation Memory:** Persistent SQLite chat sessions with configurable sliding-window LLM context.
- **Automatic Human Escalation:** Triggers escalation tickets (`ESC-XXXXXX`) on explicit human requests, high frustration, or low retrieval confidence without falsely claiming live agent connection.
- **Feedback & Admin Portal:** Thumbs-up/down feedback with comments, JWT-protected Admin Login & RBAC, Analytics KPIs, KB CRUD, Escalation queue management, and Conversation transcript viewer.

## Setup & Installation

```powershell
# 1. Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies and spaCy language model
pip install -r requirements.txt
python -m spacy download en_core_web_sm

# 3. Configure environment variables
copy .env.example .env
# Edit .env to set GEMINI_API_KEY, JWT_SECRET_KEY, and ADMIN_PASSWORD
```

## Running the Application

```powershell
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

Open in your browser:
- **SmartAssist Chat UI (Main App):** http://localhost:8000/
- **Admin Console:** http://localhost:8000/admin.html
- **Interactive API Docs (Swagger):** http://localhost:8000/docs

## Running Tests & Evaluation

```powershell
# Run full pytest suite
pytest -v

# Run automated RAG / NLP / Latency evaluation report generator
python -m tests.evaluate
```

## Deployment (Render / Railway)

- **Render:** Connect the repository and deploy using `render.yaml` (`uvicorn backend.main:app --host 0.0.0.0 --port $PORT`).
- **Railway:** Uses `Procfile` automatically. Set `GEMINI_API_KEY`, `JWT_SECRET_KEY`, `ADMIN_USERNAME`, and `ADMIN_PASSWORD` in service environment variables.

