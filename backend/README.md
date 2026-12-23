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
The default model provider is Gemini. Set `GEMINI_API_KEY` in `backend/.env`
for chat, structured extraction, and email-history embeddings. Google OAuth
can be configured using `GOOGLE_CLIENT_ID` plus `GOOGLE_CLIENT_SECRET`, a
downloaded web-client JSON file, or `GOOGLE_CLIENT_SECRET_JSON`. Keep all
credentials on the backend; the frontend only needs its public API base URL.

For production, configure these values through the backend host's secret
manager: `APP_ENV=production`, `SESSION_SECRET` (at least 32 random
characters), `TOKEN_ENCRYPTION_KEY`, `GEMINI_API_KEY`, both Google OAuth client
values, `GOOGLE_REDIRECT_URI`, `FRONTEND_ORIGIN`, and a managed PostgreSQL
`DATABASE_URL`. Register the deployed callback URL with the Google OAuth
client. Production startup rejects missing required model, session, token
encryption, or Google OAuth credentials. It also rejects localhost, non-HTTPS,
or malformed frontend origins and OAuth callback URLs; localhost defaults are
development-only, so a missing production URL cannot silently send users back
to a local machine.

## Backend layout

- `app.py` creates the FastAPI application, configures middleware, and mounts
  the routers.
- `api/routes/` groups HTTP endpoints by domain; `api/services/` owns graph
  lifecycle and reusable request operations.
- `graph/agentGraph.json` is the authoritative static definition of graph
  nodes, transitions, and conditional route maps. `graph/assistant_graph.py`
  validates that definition and binds its handler names to Python functions.
- `skills/*.md` contains the versioned skill contracts consumed by the intent
  classifier. Each file follows the required sequence: topic, purpose and
  expected output, instructions and rules (including explicit prohibitions),
  output format, examples, references and composition, and change logs.
- Skill change logs contain the semantic version and machine-readable intent.
  Update the version and document the behavior change whenever a skill's
  expected behavior, rules, or response contract changes.
- `models/`, `auth/`, `db/`, `integrations/`, `retrieval/`, and `security/`
  keep schemas, identity, persistence, external APIs, retrieval, and safety
  logic separate from HTTP handlers.

## API routes

| Router | Endpoints |
| --- | --- |
| Health | `GET /`, `GET /health` |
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