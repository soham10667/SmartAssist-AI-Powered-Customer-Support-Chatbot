# SmartAssist System Architecture

## Overview

SmartAssist is a modular AI customer support platform combining deterministic NLP preprocessing (`spaCy`), semantic vector retrieval (`all-MiniLM-L6-v2` + ChromaDB), grounded LLM response generation (Google Gemini API), SQLite conversation persistence, automatic human escalation ticketing, and an RBAC-protected Admin Dashboard.

## Component Diagram

```mermaid
flowchart LR
    subgraph Client["Frontend (HTML / CSS / JS)"]
        UI["Chatbot App (/, chat.html)"]
        AdminUI["Admin Console (admin.html)"]
    end

    subgraph API["FastAPI Backend"]
        MW["Rate Limiter & Security Middleware"]
        RChat["Chat & History Router (/chat, /history)"]
        RFeed["Feedback Router (/feedback)"]
        RAdmin["Admin Router (/admin/*)"]
    end

    subgraph Core["AI & Business Services"]
        NLP["spaCy Preprocessor + Intent & Frustration Classifier"]
        Cache["In-Memory TTL Cache"]
        RAG["Markdown Chunker + MiniLM + ChromaDB Retriever"]
        Mem["SQLite Conversation Memory"]
        Esc["Escalation Engine"]
        LLM["GeminiService (google-genai + Timeout & Fallback)"]
    end

    subgraph Storage["Persistence"]
        SQLite[("SQLite (conversations, messages, escalations, feedback, kb_articles, admin_users)")]
        Chroma[("ChromaDB Vector Store")]
        KBFiles["knowledge_base/**/*.md (32+ Articles)"]
    end

    UI --> MW
    AdminUI --> MW
    MW --> RChat & RFeed & RAdmin
    RChat --> Cache & NLP & Mem & RAG & Esc & LLM
    RFeed --> SQLite
    RAdmin --> SQLite & RAG
    Mem <--> SQLite
    Esc --> SQLite
    RAG <--> Chroma
    KBFiles -.->|"Seeded on startup & synced via Admin CRUD"| SQLite
```

## Request Lifecycle (`POST /chat`)

1. **Sanitization & Rate Limiting:** Per-IP sliding-window rate limiting and prompt-injection pattern checks guard `/chat`.
2. **Session Persistence:** `MemoryService` loads or creates the session in SQLite and stores the incoming user message.
3. **NLP Classification:** `NLPPreprocessor` (`spaCy`) lemmatizes and removes non-negation stop words; `IntentClassifier` detects the 7 intents and scores user frustration.
4. **Fast-Path & Cache:** Pure greetings return immediately; repeated queries hit the TTL cache (cleared automatically on KB edits).
5. **RAG Retrieval:** `RAGRetriever` embeds the query with `all-MiniLM-L6-v2` and fetches top-k cosine-similar chunks from ChromaDB.
6. **Escalation Check:** `EscalationService` creates an `ESC-XXXXXX` ticket in SQLite when explicit escalation is requested, frustration is high, or retrieval confidence falls below threshold.
7. **Grounded LLM Generation:** `GeminiService` generates a grounded answer within a configurable timeout, falling back gracefully to verified KB excerpts if the API fails or times out.

