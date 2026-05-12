# Code Knowledge Backend (Lightning AI + FastAPI)

Production-style backend for repository ingestion, AST-aware chunking, embedding, retrieval, and grounded code Q&A.

## Stack

- FastAPI + Uvicorn
- Transformers + PyTorch
- `Qwen/Qwen2.5-Coder-3B-Instruct` for grounded responses
- `FlagEmbedding` with `BAAI/bge-m3` for embeddings
- FAISS for vector index persistence
- Tree-sitter for symbol parsing
- SQLite for metadata persistence

## Directory Layout

```
backend/
  app/
    api/
      __init__.py
      routes_projects.py
      routes_chat.py
      routes_admin.py
    core/
      config.py
      logging.py
      models.py
      db.py
    ingestion/
      repository_service.py
    parsing/
      tree_sitter_service.py
      chunking_service.py
    embeddings/
      bge_m3_service.py
    indexing/
      faiss_service.py
      indexing_service.py
    retrieval/
      retrieval_service.py
    llm/
      qwen_service.py
      prompts.py
    docsgen/
      summary_service.py
  scripts/
    smoke_test.py
  data/
    repos/
    indexes/
    cache/
    tmp/
  .env.example
  requirements.txt
  main.py
  README.md
```

## Quick Start

1. Create a Python 3.10+ env in Lightning AI Studio.
2. Install dependencies:

```bash
cd backend
pip install -r requirements.txt
cp .env.example .env
```

The requirements include `FlagEmbedding` for BGE-M3 embeddings, `einops` for model support, and `accelerate` for Qwen model loading with `device_map="auto"`.

3. Run API:

```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Default CORS origins allow local frontend development on ports 5173 and 3000. Override with `CORS_ALLOW_ORIGINS` in `.env` when needed.

## Qwen Memory Tuning (T4-friendly Defaults)

- `QWEN_MAX_INPUT_TOKENS=2048`
- `QWEN_MAX_NEW_TOKENS=128`

The service enforces hard caps in code (`2048` input tokens, `128` new tokens) even if environment values are set higher. This protects the chat endpoint from GPU OOM caused by overly long prompts or responses.

4. Run smoke test from another terminal:

```bash
python scripts/smoke_test.py
```

## API Endpoints

- `POST /auth/google`
- `GET /auth/me`
- `POST /auth/logout`
- `POST /projects`
- `POST /projects/{project_id}/upload-zip`
- `POST /projects/{project_id}/index`
- `GET /projects`
- `GET /projects/{project_id}`
- `POST /projects/{project_id}/chat`
- `GET /projects/{project_id}/docs`

## Notes

- Index files are stored at `data/indexes/project_{id}.index` and `data/indexes/project_{id}.meta.json`.
- Repository files are stored in `data/repos/{project_id}` by default.
- Zip extraction includes path traversal safeguards and ignores common junk/build directories and binary files.

## Auth Configuration

Google sign-in is verified on the backend and exchanged for an app session cookie.

Required environment variables:

- `GOOGLE_CLIENT_ID`: Google OAuth web client ID.
- `SESSION_SECRET`: strong random secret used to sign session cookies.
- `SESSION_COOKIE_NAME`: cookie key name (default `codeintel_session`).
- `SESSION_TTL_SECONDS`: session lifetime in seconds.
- `SESSION_COOKIE_SECURE`: set `true` in production HTTPS.
