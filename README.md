# MedRAG — Medical Document Question-Answering System

A full-stack web application for uploading medical documents and asking natural-language questions grounded entirely in those documents. Every answer is backed by citations traceable to exact pages and sections. All inference runs locally or via fast cloud APIs — no OpenAI required.

---

## Architecture

```
Frontend (React + TypeScript + Vite + Tailwind CSS)
    │  REST API (Axios)
    ▼
Backend (Python + FastAPI)
    │
    ├── Document Service      → upload, validate, store, delete
    ├── Processing Service    → extract text, clean, chunk, section-detect
    ├── Indexing Service      → embed chunks → ChromaDB
    ├── Chat Service          → semantic retrieval → Groq LLM → grounded answer
    └── Conversation Service  → persist messages + citations
    │
    ├── PostgreSQL    → documents, chunks, conversations, messages, citations
    ├── ChromaDB      → MedCPT embeddings + vector similarity search
    └── Local storage → uploaded document files
```

---

## Technology Stack

| Layer        | Technology                                            |
|--------------|-------------------------------------------------------|
| Frontend     | React 18, TypeScript, Vite, Tailwind CSS, Zustand     |
| Backend      | Python 3.12, FastAPI, Pydantic v2, Uvicorn            |
| Database     | PostgreSQL, SQLAlchemy (async), Alembic               |
| Vector store | ChromaDB (local HTTP server)                          |
| Embeddings   | **MedCPT** (ncbi/MedCPT-Article-Encoder + Query-Encoder) — biomedical HuggingFace models |
| LLM          | **Groq** (`qwen/qwen3.8-27b`) — fast cloud inference, ~1s responses |
| PDF parsing  | PyMuPDF                                               |
| DOCX parsing | python-docx                                           |

---

## Folder Structure

```
.
├── backend/
│   ├── app/
│   │   ├── api/              # FastAPI routers (documents, chat, conversations, health)
│   │   ├── core/             # Config, logging, security, dependencies
│   │   ├── db/               # ORM models, session, Alembic migrations
│   │   ├── schemas/          # Pydantic request/response schemas
│   │   ├── services/         # Business logic
│   │   │   ├── embedding/    # MedCPT dual-encoder provider
│   │   │   ├── llm/          # Groq provider (+ local HF fallback)
│   │   │   ├── vector_store/ # ChromaDB abstraction
│   │   │   ├── indexing_service.py
│   │   │   ├── processing_service.py
│   │   │   └── document_service.py
│   │   └── pipeline/         # Phase 3: extraction, cleaning, chunking
│   │       ├── extraction/   # PDF / DOCX / TXT / image parsers
│   │       └── processing/   # Cleaner, section detector, chunker
│   ├── models/               # Downloaded HuggingFace model weights (git-ignored)
│   │   ├── medcpt/article/   # ncbi/MedCPT-Article-Encoder
│   │   ├── medcpt/query/     # ncbi/MedCPT-Query-Encoder
│   │   └── llm/              # google/flan-t5-base (local fallback)
│   ├── scripts/
│   │   └── download_models.py   # Downloads all HuggingFace models
│   ├── tests/                # pytest test suite
│   ├── alembic/              # DB migrations
│   ├── requirements.txt
│   └── Dockerfile
│
├── frontend/
│   └── src/
│       ├── pages/            # Dashboard, DocumentLibrary, DocumentDetails,
│       │                     #   Chat, ConversationHistory, ConversationDetail, Settings
│       ├── components/       # layout/, common/ (LoadingSpinner, StatusBadge, …)
│       ├── api/              # Typed Axios client wrappers
│       ├── store/            # Zustand (chat, ui)
│       └── types/            # TypeScript interfaces
│
├── .env.example              # Template — copy to .env
├── .env                      # Your local config (git-ignored)
├── docker-compose.dev.yml
└── setup_db.sql              # Manual DB setup (alternative to Alembic)
```

---

## Quick Start

### Prerequisites

- Python 3.12+
- Node 18+
- PostgreSQL 16
- ~3 GB free disk space (for MedCPT + flan-t5-base model weights)

### 1. Clone and configure

```bash
cp .env.example .env
# Edit .env — set DATABASE_URL, GROQ_API_KEY
```

### 2. Backend setup

```bash
# Create virtual environment from project root
py -3.12 -m venv .venv

# Activate virtual environment
.\.venv\Scripts\Activate.ps1

# Move to backend folder
cd backend       # Windows
# source .venv/bin/activate   # Mac/Linux

pip install -r requirements.txt

# Download HuggingFace models (~2.4 GB, one-time)
python scripts/download_models.py

# Run database migrations
alembic upgrade head
```

### 3. Start services (3 terminals)

**Terminal 1 — ChromaDB vector store:**
```bash
cd D:\MedRag_Project\backend
chroma run --host 127.0.0.1 --port 8001 --path .\chroma_data
```

**Terminal 2 — FastAPI backend:**
```bash
cd D:\MedRag_Project\backend
& D:\MedRag_Project\.venv\Scripts\Activate.ps1
python main.py
```

**Terminal 3 — React frontend:**
```bash
cd frontend
npm install
npm run dev
# Opens at http://localhost:5173
```

### 4. Use the app

1. Open `http://localhost:5173`
2. Go to **Documents** → upload a PDF, DOCX, TXT, or image-based medical report (OCR supported)
3. Wait for status to show **Ready** (processing + indexing happens automatically)
4. Go to **Chat** → ask questions about your document
5. View **Conversations** to review past Q&A sessions with citations

---

## Environment Variables

Copy `.env.example` to `.env` and fill in:

| Variable              | Description                                     | Default                    |
|-----------------------|-------------------------------------------------|----------------------------|
| `DATABASE_URL`        | PostgreSQL async connection string              | `postgresql+asyncpg://...` |
| `LLM_PROVIDER`        | `groq` (recommended) or `huggingface_local`     | `groq`                     |
| `GROQ_API_KEY`        | Groq API key — get free at console.groq.com     | —                          |
| `GROQ_MODEL`          | Groq model ID                                   | `qwen/qwen3.8-27b`         |
| `EMBEDDING_PROVIDER`  | `huggingface_medcpt` (biomedical, recommended)  | `huggingface_medcpt`       |
| `MEDCPT_ARTICLE_PATH` | Local path to MedCPT Article Encoder            | `./models/medcpt/article`  |
| `MEDCPT_QUERY_PATH`   | Local path to MedCPT Query Encoder              | `./models/medcpt/query`    |
| `VECTOR_STORE`        | `chroma`                                        | `chroma`                   |
| `CHROMA_HOST`         | ChromaDB host                                   | `localhost`                |
| `CHROMA_PORT`         | ChromaDB port                                   | `8001`                     |
| `CHUNK_SIZE`          | Target characters per chunk                     | `400`                      |
| `CHUNK_OVERLAP`       | Overlap characters between chunks               | `80`                       |
| `TOP_K_DENSE`         | Vectors retrieved from ChromaDB per query       | `5`                        |
| `MIN_RETRIEVAL_SCORE` | Minimum cosine similarity for a chunk to count  | `0.5`                      |

---

## RAG Pipeline

```
Document Upload
    ↓ Phase 3: Extraction (PyMuPDF / python-docx / stdlib)
    ↓ Cleaning (whitespace, ligatures, artifacts)
    ↓ Section Detection (keyword-based heading propagation)
    ↓ Chunking (paragraph-first, sentence fallback, configurable size/overlap)
    ↓ PostgreSQL (DocumentChunk rows with page + section metadata)
    ↓ MedCPT Article Encoder → 768-dim embedding per chunk
    ↓ ChromaDB (cosine similarity index)

User Question
    ↓ MedCPT Query Encoder → 768-dim query embedding
    ↓ ChromaDB similarity search (top_k_dense results)
    ↓ Score threshold filter (min_retrieval_score)
    ↓ If no results → abstain (no LLM call)
    ↓ Context builder (numbered chunks with source metadata)
    ↓ Groq LLM (grounded prompt, inline citations [1][2]…)
    ↓ Answer + citations saved to PostgreSQL
    ↓ Response with answer + source metadata
```

**Abstention**: if no chunk scores above `MIN_RETRIEVAL_SCORE`, the system returns
"I could not find relevant information in the provided documents" — Groq is never called
with insufficient evidence.

---

## Embedding Models

| Model | HuggingFace ID | Used for | Dimension |
|-------|---------------|----------|-----------|
| MedCPT Article Encoder | `ncbi/MedCPT-Article-Encoder` | Indexing document chunks | 768 |
| MedCPT Query Encoder | `ncbi/MedCPT-Query-Encoder` | Encoding user questions | 768 |

These are **separate BERT-based models** fine-tuned on 255K+ biomedical article-query pairs
from PubMed. Using the correct encoder for each role is critical for retrieval quality.
Run `python scripts/download_models.py` to download them locally (~440 MB each).

---

## Document Status Lifecycle

```
UPLOADED → PROCESSING → INDEXING → READY
                     ↘           ↘
                      FAILED      FAILED
```

| Status     | Meaning                                                    |
|------------|------------------------------------------------------------|
| UPLOADED   | File saved; pipeline queued                               |
| PROCESSING | Text extraction + cleaning in progress                    |
| INDEXING   | Chunking in progress                                      |
| READY      | Chunks in PostgreSQL; vectors in ChromaDB; searchable     |
| FAILED     | Error — `error_message` field has details                 |

---

## API Reference

Interactive Swagger UI: `http://localhost:8000/api/docs`

| Method | Path                              | Description                          |
|--------|-----------------------------------|--------------------------------------|
| GET    | `/api/health`                     | Service health (DB, ChromaDB, LLM)   |
| POST   | `/api/documents/upload`           | Upload PDF / DOCX / TXT              |
| GET    | `/api/documents`                  | List documents with status           |
| GET    | `/api/documents/{id}`             | Document details + chunk count       |
| DELETE | `/api/documents/{id}`             | Delete document, chunks, vectors     |
| POST   | `/api/documents/{id}/reindex`     | Re-process + re-index a document     |
| POST   | `/api/documents/{id}/index`       | Index existing chunks into ChromaDB  |
| GET    | `/api/documents/{id}/chunks`      | Preview chunks (debug)               |
| POST   | `/api/chat/query`                 | Ask a question (RAG)                 |
| GET    | `/api/conversations`              | List conversation history            |
| GET    | `/api/conversations/{id}`         | Full conversation with citations     |
| DELETE | `/api/conversations/{id}`         | Delete a conversation                |

All responses use the standard envelope:
```json
{ "success": true, "data": { ... }, "error": null }
```

---

## Running Tests

```bash
cd backend
.venv\Scripts\python.exe -m pytest tests/ -v -m "not slow"
```

Test files:

| File | Coverage |
|------|----------|
| `test_documents.py` | Upload, list, delete, reindex endpoints |
| `test_processing.py` | Text cleaner, section detector, chunker, parsers |
| `test_phase3_db.py` | DB integration: chunk storage, reprocessing idempotency |
| `test_phase4.py` | Embedding provider, ChromaDB indexing, retrieval |
| `test_medcpt.py` | MedCPT dual-encoder loading and routing |
| `test_local_llm.py` | Local HF LLM provider (mock-based) |
| `test_health.py` | Health endpoint service checks |
| `test_security.py` | Filename sanitisation, extension validation |

---

## Production (Docker)

```bash
# Copy environment template
Copy-Item .env.example .env

# Edit .env and add your configuration
notepad .env
```

Frontend: `http://localhost:80`  
API docs: `http://localhost:8000/api/docs`

---

## Medical Disclaimer

MedRAG is a research prototype. It is **not** a substitute for professional medical advice,
diagnosis, or treatment. Always consult a qualified healthcare provider for medical decisions.
