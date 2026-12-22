# Backend

The backend is a FastAPI application backed by LangGraph. Run commands from
this directory.

## Local development

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
alembic upgrade head
uvicorn app:app --reload
```

The API is available at `http://localhost:8000`; OpenAPI documentation is at
`/docs`. SQLite and an in-memory graph checkpointer are used locally by
default. Set `DATABASE_URL` to PostgreSQL to use durable graph checkpoints.

## Backend layout

- `app.py` creates the FastAPI application, configures middleware, and mounts
  the routers.
- `api/routes/` groups HTTP endpoints by domain; `api/services/` owns graph
  lifecycle and reusable request operations.
- `graph/agentGraph.json` is the authoritative static definition of graph
  nodes, transitions, and conditional route maps. `graph/assistant_graph.py`
  validates that definition and binds its handler names to Python functions.
- `skills/*.md` contains the versioned skill contracts consumed by the intent
  classifier. Each skill has a title, purpose, input, output, implementation,
  version, and intent.
- `models/`, `auth/`, `db/`, `integrations/`, `retrieval/`, and `security/`
  keep schemas, identity, persistence, external APIs, retrieval, and safety
  logic separate from HTTP handlers.

## API routes

| Router | Endpoints |
| --- | --- |
| Health | `GET /health` |
| Authentication | `/auth/*` |
| Chat | `POST /chat`, `/chat/stream`, `/chat/approve` |
| Email history | `GET /history/status`, `POST /history/index` |

## Skill versioning

Add one Markdown file per user-facing skill in `skills/`. Keep the required
sections and `Intent` stable; bump the semantic `Version` when behavior,
inputs, or outputs change. The runtime validates these documents at startup
and builds the LLM intent catalog from their summaries, so malformed or
duplicate intent definitions fail clearly instead of being silently ignored.

## Tests

```powershell
python -m pytest -q
```