# AI Knowledge Base & Documentation Assistant

> A centralized company knowledge base with semantic search and cited answers.

![Level](https://img.shields.io/badge/level-Beginner-blue)
![Stack](https://img.shields.io/badge/stack-FastAPI%20%7C%20Next.js%20%7C%20pgvector-indigo)
![RAG](https://img.shields.io/badge/RAG-LangChain-green)
![Status](https://img.shields.io/badge/status-backend%20ready-success)

**Project 2 of 10** in the *RAG Learning Roadmap* — practical Retrieval-Augmented Generation projects on one consistent architecture, from beginner to expert.

---

## Overview

**Knowledge Base Assistant** is a company documentation system where admins upload internal policies, FAQs, and guides, and employees ask questions in plain English. Answers are generated only from indexed documents and always include source citations (filename, section/page, and match score).

It is built as a full-stack RAG app:

- **Backend:** FastAPI + LangChain + PostgreSQL/pgvector (auth, categories, documents, search, ask, streaming, admin stats)
- **Frontend:** Next.js (App Router) + TypeScript + Tailwind CSS
- **Deploy:** Docker Compose (Postgres, API, web)

Sample company docs ship under `sample-docs/` (HR, IT, Engineering, Finance) so you can try the pipeline immediately.

---

## Screenshots

### Ask with citations

Chat answers stay grounded in your documents. Citation chips like `[1]` map to expandable source passages with match scores.

![Ask with citations](docs/screenshots/chat-with-citations.jpg)

### Document management

Upload PDF, DOCX, TXT, or Markdown, assign categories, track indexing status (`processing` → `ready` / `failed`), and re-index when a file changes.

![Document management](docs/screenshots/documents-management.jpg)

### Semantic search

Browse the most relevant passages without generating an answer — useful for exploration and debugging retrieval quality.

![Semantic search](docs/screenshots/semantic-search.jpg)

### Admin dashboard

Usage totals, queries over time, top questions, documents by category, recent queries, and failed indexes.

![Admin dashboard](docs/screenshots/admin-dashboard.jpg)

### Live API docs

Interactive OpenAPI (Swagger) UI from the running backend at `/docs`.

![API documentation](docs/screenshots/api-docs.png)

---

## Features

### Knowledge & retrieval

| Feature | Details |
| --- | --- |
| Multi-format upload | PDF, DOCX, TXT, Markdown (`.md` / `.markdown`) |
| Categories | Organize docs (HR, IT, Engineering, …); filter search and ask by category |
| Chunking + metadata | Overlapping chunks keep `filename`, `category`, Markdown `section`, PDF `page` |
| Semantic search | Cosine nearest-neighbour over pgvector (HNSW) |
| Hybrid reranking | Blends vector similarity with keyword coverage (no extra model) |
| Cited answers | LLM answers only from retrieved context; cites `[1]`, `[2]`, … |
| Streaming answers | `POST /api/ask/stream` streams SSE: `sources` → `token`* → `done` |
| Re-index | Re-run load → chunk → embed for an existing file |
| Query history | Every ask is stored for the admin dashboard |

### Auth & roles

| Feature | Details |
| --- | --- |
| Register / login | JWT access tokens (`Authorization: Bearer …`) |
| Roles | `employee` (ask/search/list) and `admin` (upload, categories, reindex, delete, stats) |
| Seeded admin | Optional `ADMIN_EMAIL` / `ADMIN_PASSWORD` created on API startup |
| Registration toggle | `ALLOW_REGISTRATION=true\|false` |

### Operations

| Feature | Details |
| --- | --- |
| Health checks | `/api/health` (liveness), `/api/health/ready` (DB) |
| Background indexing | Upload returns `202`; ingestion runs as a FastAPI background task |
| Demo providers | Offline hashing embeddings + extractive chat — run without API keys |
| Real providers | OpenAI or Gemini for chat and embeddings; optional local sentence-transformers |
| Docker Compose | Postgres+pgvector, backend, frontend in one stack |
| Sample seed | `python -m app.seed` indexes `sample-docs/` into categories |

---

## How it works

```
Upload (admin)
  → validate & store file
  → background: load → chunk → embed → upsert into pgvector
  → document status: processing → ready | failed

Ask / Search (employee or admin)
  → embed question
  → retrieve top candidates (optional category filter)
  → hybrid rerank → top-k
  → (ask only) prompt LLM with numbered passages → answer + citations
  → persist query for analytics
```

Architecture:

```
Next.js Frontend (React · TypeScript · Tailwind)
        │  REST / SSE  (+ Bearer JWT)
        ▼
FastAPI Backend (Auth · Documents · Categories · RAG · Admin)
        │
        ▼
RAG Pipeline (LangChain): Loader → Chunker → Embeddings → Retriever → Reranker → LLM
        │                                         │
        ▼                                         ▼
PostgreSQL (users, categories,        pgvector (chunk embeddings, HNSW)
documents, queries)                   Providers: OpenAI · Gemini · demo · local
```

---

## Tech stack

| Layer | Technology |
| --- | --- |
| Frontend | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4 |
| Backend | Python 3.12, FastAPI, Pydantic Settings, Alembic |
| Auth | JWT (API); Auth.js / NextAuth ready via env (`AUTH_SECRET`, `NEXTAUTH_URL`) |
| Database | PostgreSQL 16 + **pgvector** (cosine / HNSW) |
| RAG | LangChain (`langchain-core`, text splitters, OpenAI / Gemini integrations) |
| LLM / embeddings | OpenAI, Google Gemini, or offline **demo** providers |
| Packaging | Docker Compose, multi-service |

---

## Project structure

```
knowledge-base-assistant/
├── frontend/                 # Next.js UI
│   ├── src/app/              # App Router pages
│   ├── src/components/       # Chat, sidebar, upload, toasts
│   ├── src/hooks/            # Client data hooks
│   └── src/lib/              # Typed API client
├── backend/                  # FastAPI app
│   ├── app/
│   │   ├── api/              # Routes: auth, categories, documents, rag, admin
│   │   ├── core/             # Config, DB, security, errors
│   │   ├── models/           # SQLAlchemy: users, categories, documents, chunks, queries
│   │   ├── schemas/          # Pydantic request/response models
│   │   ├── services/         # Business logic + ingestion
│   │   ├── rag/              # Loaders, chunking, retriever, reranker, pipeline, providers
│   │   ├── seed.py           # Load sample-docs into the DB
│   │   └── main.py
│   ├── alembic/              # Migrations (incl. vector extension + HNSW index)
│   ├── tests/                # Auth, docs, categories, RAG, admin, migrations
│   └── Dockerfile
├── sample-docs/              # Demo corpus by category (hr, it, engineering, finance)
├── docs/screenshots/         # README images
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## Quick start

### 1. Configure environment

```bash
cp .env.example .env
# Set at least:
#   JWT_SECRET=$(openssl rand -base64 32)
#   AUTH_SECRET=$(openssl rand -base64 32)
#   ADMIN_EMAIL / ADMIN_PASSWORD
# For real answers (optional): OPENAI_API_KEY or GEMINI_API_KEY
# Or use offline demo mode:
#   LLM_PROVIDER=demo
#   EMBEDDING_PROVIDER=demo
#   EMBEDDING_DIMENSIONS=384   # keep in sync with the vector column / migration
```

### 2. Start with Docker (recommended)

```bash
docker compose up --build
```

| Service | URL |
| --- | --- |
| Web UI | http://localhost:3000 |
| API | http://localhost:8000 |
| Swagger | http://localhost:8000/docs |
| Postgres | localhost:5434 |

### 3. Or run locally (DB in Docker)

```bash
# Database only
docker compose up -d db

# Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000

# Seed sample documents (another terminal, same venv)
cd backend && python -m app.seed

# Frontend
cd frontend
npm install
npm run dev
```

Open http://localhost:3000.

- `/login` — sign in / register  
- `/` — ask with citations + category filter  
- `/documents` — list, upload (admin), reindex/delete  
- `/admin` — usage dashboard (admin only)  

Sign in with the admin account, upload or use seeded docs, then ask:

> How many days of annual leave do employees receive?

---

## API reference

Interactive docs: **http://localhost:8000/docs** (Authorize with a Bearer token from `/api/auth/login`).

| Method | Path | Auth | Purpose |
| --- | --- | --- | --- |
| `GET` | `/api/health` | — | Liveness |
| `GET` | `/api/health/ready` | — | DB readiness |
| `POST` | `/api/auth/register` | — | Create employee account |
| `POST` | `/api/auth/login` | — | Get JWT + user |
| `GET` | `/api/auth/me` | user | Current user |
| `GET` | `/api/categories` | user | List categories (+ doc counts) |
| `POST` | `/api/categories` | admin | Create category |
| `PATCH` | `/api/categories/{id}` | admin | Rename / update |
| `DELETE` | `/api/categories/{id}` | admin | Delete (docs become uncategorised) |
| `POST` | `/api/documents` | admin | Upload + background index (`202`) |
| `GET` | `/api/documents` | user | List / filter by category, status, name |
| `GET` | `/api/documents/{id}` | user | Document detail |
| `PATCH` | `/api/documents/{id}` | admin | Rename / change category |
| `DELETE` | `/api/documents/{id}` | admin | Delete file + chunks |
| `POST` | `/api/documents/{id}/reindex` | admin | Re-run ingestion (`202`) |
| `GET` | `/api/search?q=` | user | Semantic passages (+ optional `category_id`) |
| `POST` | `/api/ask` | user | Cited answer (JSON) |
| `POST` | `/api/ask/stream` | user | Cited answer (SSE) |
| `GET` | `/api/admin/stats` | admin | Dashboard aggregates |

Example:

```bash
TOKEN=$(curl -s -X POST http://localhost:8000/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"admin@example.com","password":"YOUR_PASSWORD"}' \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

curl -s -X POST http://localhost:8000/api/ask \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"question":"What is the remote work equipment stipend?"}'
```

---

## Sample documents

| Category | File | Topics |
| --- | --- | --- |
| HR | `leave-policy.md` | Annual / sick / parental leave |
| HR | `remote-work-policy.md` | Eligibility, stipend, VPN |
| IT | `security-guidelines.md` | Device & data security |
| Engineering | `onboarding-guide.md` | Engineering onboarding |
| Finance | `expense-policy.md` | Expenses & receipts |

Load them with:

```bash
cd backend && python -m app.seed
```

---

## Configuration

All settings come from `.env` (see `.env.example`). Important variables:

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | Postgres URL (default host port **5434**) |
| `JWT_SECRET` | Signs API access tokens |
| `AUTH_SECRET` / `NEXTAUTH_URL` | Frontend Auth.js |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | Seeded admin on startup |
| `LLM_PROVIDER` | `openai` · `gemini` · `demo` |
| `EMBEDDING_PROVIDER` | `openai` · `gemini` · `local` · `demo` |
| `EMBEDDING_DIMENSIONS` | Must match the `chunks.embedding` column |
| `OPENAI_API_KEY` / `GEMINI_API_KEY` | Provider credentials |
| `NEXT_PUBLIC_API_URL` | Browser → API base URL |
| `CORS_ORIGINS` | Allowed browser origins for the API |

If you change `EMBEDDING_DIMENSIONS` or the embedding model family, run a new migration (if the vector size changes) and re-index all documents.

---

## Development

```bash
# Backend tests (uses the DB + demo providers; no cloud keys required)
cd backend
source .venv/bin/activate
pytest -q

# Lint
ruff check .

# Frontend
cd frontend
npm run lint
npm run typecheck
npm run build
```

Backend test coverage includes auth, categories, documents, RAG ask/search/stream, admin stats, and migrations.

---

## What you will learn

- Multi-document RAG with **metadata filtering** (categories)
- Chunking that preserves structure (Markdown headers, PDF pages)
- Vector search with **pgvector** (HNSW + cosine)
- Simple hybrid **reranking** without a second model
- Grounded prompting and **source citations**
- JWT auth with role-based endpoints
- Background document indexing and status tracking
- Admin analytics over stored queries

---

## Limitations

- Scanned PDFs without a text layer are not OCR’d — they fail with a clear error.
- The demo embedding/chat providers are for local tryouts only; use OpenAI or Gemini for real quality.
- The API has no rate limiting; keep it on a private network or put a gateway in front.
- Frontend Auth.js / full admin UI pages should be aligned with the API routes you enable in production.

---

## License

MIT — use and adapt for learning or internal tools.
