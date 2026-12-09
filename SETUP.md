# MedRAG — Setup Guide for New Machine

Follow these steps in order to run MedRAG locally.

---

## Prerequisites

Install these before anything else:

| Tool | Version | Download |
|------|---------|----------|
| Python | 3.12+ | https://python.org |
| Node.js | 18+ | https://nodejs.org |
| PostgreSQL | 16 | https://postgresql.org |

---

## Step 1 — Configure environment

```bash
# In the project root
cp .env.example .env
```

Open `.env` and fill in:

```
DATABASE_URL=postgresql+asyncpg://postgres:YOUR_PASSWORD@127.0.0.1:5432/medrag
POSTGRES_PASSWORD=YOUR_PASSWORD

GROQ_API_KEY=your_groq_api_key_here
```

Get a free Groq API key at: https://console.groq.com/keys

Do the same for `backend/.env` (same values).

---

## Step 2 — Create the database

Open **pgAdmin** or **psql** and run:

```sql
CREATE DATABASE medrag;
```

Or run the included script:
```bash
psql -U postgres -f setup_db.sql
```

---

## Step 3 — Backend setup

```bash
cd backend

# Create virtual environment
python -m venv .venv

# Activate it
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # Mac / Linux

# Install dependencies
pip install -r requirements.txt

# Download AI models (~2.4 GB, one-time — takes a few minutes)
python scripts/download_models.py

# Run database migrations
alembic upgrade head
```

---

## Step 4 — Frontend setup

```bash
cd frontend
npm install
```

---

## Step 5 — Start the app (3 terminals)

**Terminal 1 — ChromaDB (vector database):**
```bash
cd backend
.venv\Scripts\python.exe -m chromadb.cli.cli run --host localhost --port 8001 --path ./chroma_data
```

**Terminal 2 — FastAPI backend:**
```bash
cd backend
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

**Terminal 3 — React frontend:**
```bash
cd frontend
npm run dev
```

---

## Step 6 — Open the app

Go to: **http://localhost:5173**

---

## How to use

1. **Documents** tab → Upload a PDF, DOCX, or TXT medical document
2. Wait for status to show **Ready** (processing + indexing happens automatically)
3. **Chat** tab → Ask questions about your document
4. **Conversations** tab → Review past Q&A sessions

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `DATABASE_URL` error | Check PostgreSQL is running and credentials are correct |
| ChromaDB dimension error | Delete `backend/chroma_data/` folder and re-index documents |
| Groq API error | Check `GROQ_API_KEY` in `backend/.env` |
| Models not found | Run `python scripts/download_models.py` from `backend/` |
| Port 8000 in use | Kill the old process: `netstat -ano \| findstr :8000` then `taskkill /PID <pid> /F` |

---

## API documentation

Swagger UI: http://localhost:8000/api/docs
