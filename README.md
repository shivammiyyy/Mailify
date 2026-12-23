# AI Personal Assistant

A production-style AI personal assistant: a **LangGraph** agent behind a
**FastAPI** API and a **Next.js** chat UI, wired to Gmail and Google Calendar,
with a **policy layer** that classifies every action by risk and a
**human-in-the-loop approval** gate before anything user-facing happens.
Multi-user (Google sign-in + guest mode), durable state in Postgres, and
deployable as two containers — see [`docs/deploy.md`](docs/deploy.md).

## Live deployment

| Service | URL |
| --- | --- |
| Frontend | <https://mailaiagentmcp.netlify.app/> |
| Backend API | <https://mailify-zk56.onrender.com/> |
| Backend health check | <https://mailify-zk56.onrender.com/health> |
| Backend service status | <https://mailify-zk56.onrender.com/> |

The backend root and `/health` endpoints return a small JSON status response.
They are suitable for a browser check or a hosting-platform health probe; they
do not expose credentials or prove that every external integration is healthy.

### Google OAuth client setup

In **Google Cloud Console → APIs & Services → Credentials**, create or edit an
OAuth 2.0 Client ID of type **Web application**. Add these exact values:

**Authorized JavaScript origins**

```text
https://mailaiagentmcp.netlify.app
```

**Authorized redirect URIs**

```text
https://mailaiagentmcp.netlify.app/api/auth/google/callback
```

Do not add a trailing slash or a path to the JavaScript origin. The redirect URI
must match the value sent in the OAuth request exactly. In production, the
`/api` path is proxied by Netlify to Render. This makes the browser use one
first-party origin for the frontend, API, and session cookie, avoiding
third-party-cookie restrictions that can leave `/auth/me` unauthenticated.
For local development, also register the local origin and callback:
`http://localhost:8000` and `http://localhost:8001/auth/google/callback`.

Configure these values in the **backend's** Render environment, not in Netlify
or client-side code:

| Backend environment variable | Value |
| --- | --- |
| `FRONTEND_ORIGIN` | `https://mailaiagentmcp.netlify.app` |
| `GOOGLE_REDIRECT_URI` | `https://mailaiagentmcp.netlify.app/api/auth/google/callback` |
| `GOOGLE_CLIENT_ID` | OAuth Web application client ID |
| `GOOGLE_CLIENT_SECRET` | OAuth Web application client secret |
| `GEMINI_API_KEY` | Gemini API key |
| `SESSION_SECRET` | Random secret of at least 32 characters |
| `TOKEN_ENCRYPTION_KEY` | Fernet key used to encrypt stored Google tokens |
| `DATABASE_URL` | Managed PostgreSQL connection URL |
| `APP_ENV` | `production` |

The backend now rejects production startup if `FRONTEND_ORIGIN` or
`GOOGLE_REDIRECT_URI` is missing, points to localhost, is not HTTPS, or has an
unexpected path. Localhost defaults are development-only; set the deployed
values above in Render's **backend service environment** and redeploy. If the
service already has a manually configured `GOOGLE_REDIRECT_URI`, update that
existing Render variable explicitly; the runtime uses the service environment
and will not replace a stale dashboard value merely because the blueprint has
been updated.

In the Netlify site environment, set the public API base path and trigger a new
frontend build:

```text
NEXT_PUBLIC_API_BASE_URL=/api
```

`frontend/netlify.toml` configures `/api/*` to proxy to the Render backend and
sets this base path for Netlify builds. If the backend hostname changes, update
the proxy target in that file and the Render `GOOGLE_REDIRECT_URI` as needed.

Keep the OAuth client secret, Gemini API key, session secret, token encryption
key, and database URL server-side. Never put them in a `NEXT_PUBLIC_*` variable
or commit them to the repository. See [`docs/deploy.md`](docs/deploy.md) for
host-specific deployment notes.

## Features

- Chat assistant with token streaming (SSE), Gemini support, and optional OpenAI/Ollama providers
- **Hybrid intent classifier**: deterministic keyword routing with an LLM
  "second opinion" only when the keywords are unsure
- Gmail: unread-email summaries, draft creation, reply drafts, **send** (gated)
- Google Calendar: event creation, conflict detection, Google Meet links,
  **event deletion** (gated)
- **RAG over your email history**: `Index email history` embeds recent Gmail;
  recall questions ("when does our contract renew?") are answered from the
  index with inline citations back to each message
- **Prompt-injection defense-in-depth**: the boundary is the approval gate —
  send / delete / draft always require a human, so an injection in an email
  body can't cause an action even if nothing detects it. On top of that, every
  piece of untrusted email text is fenced as data and run through a heuristic
  screen; a hit is surfaced to the user and bumps the policy decision. The
  screen is a filter, not the wall — `eval/redteam.py` measures it honestly
  (near-100% on literal attacks, ~75% on paraphrases, the rest contained)
- **Policy + approval**: read-only actions run freely; state-changing and
  high-risk actions are gated by an explicit approve/reject step
- **Multi-user**: "Sign in with Google" (the OAuth grant *is* the login) or a
  guest session (chat + memory + tasks, no Google data). Per-user Google tokens
  encrypted at rest; signed session cookie
- **Durable state**: conversation checkpoints, preferences, tasks, tokens, and
  email-history vectors all in Postgres (SQLite for local/tests) via
  `DATABASE_URL`; Alembic migrations
- Daily briefing (emails + calendar + tasks), task / follow-up tracking,
  meeting-prep assistant
- LangSmith tracing on every node

## Architecture

```mermaid
flowchart TD
    UI["Next.js chat UI<br/>+ approval cards"] -->|POST /chat| API["FastAPI"]
    API --> G["LangGraph assistant graph"]

    UI -->|Sign in with Google / guest| AUTH["/auth · session cookie<br/>per-user encrypted tokens"]

    subgraph G["LangGraph assistant graph"]
        DI["detect_intent"] --> PREP["prepare_* node<br/>(LLM structured extraction)"]
        PREP --> POL["policy_check<br/>risk → allow / require_approval / deny / clarify"]
        POL -->|allow| TOOL["Gmail / Calendar tool"]
        POL -->|require_approval| INT["interrupt() → wait for human"]
        INT -->|Command(resume=approved)| TOOL
        TOOL --> DONE["reply"]
    end

    DI -->|recall question| RET["retrieve_history<br/>embed query → cosine top-k"]
    RET --> GUARD["guard: fence + injection scan"]
    GUARD --> ANS["grounded answer + citations"]

    G <-->|"checkpoints · memory · tasks · tokens"| DB[("Postgres<br/>(SQLite locally)")]
    RET <-->|vector search| VDB[("email_chunks<br/>pgvector / SQLite+NumPy")]
    AUTH <--> DB
    TOOL <-->|Gmail / Calendar API| GOOG["Google APIs"]
    G -.->|traces| LS["LangSmith"]
```

State persistence is `DATABASE_URL`-driven: `InMemorySaver` + SQLite locally
(the test suite needs no database), `PostgresSaver` + pgvector in production.

The graph's nodes, entry point, and transitions are maintained in
`backend/graph/agentGraph.json`; Python binds the declared handler names and
validates the definition when building the graph. Intent routing and action
policy remain explicit Python functions. Runtime-loaded skill specifications
live in `backend/skills/` and provide the intent classifier with the versioned
capability catalog.

### Retrieval + guardrails

`Index email history` (button, `POST /history/index`, or
`python -m retrieval.ingest`) pulls recent Gmail, extracts plain-text bodies,
chunks them (~1000 chars / 150 overlap), embeds with Gemini or OpenAI,
and upserts into a SQLite vector store — idempotent per message. A recall
question routes to `retrieve_history` (embed the query, NumPy cosine top-k) and
then to `respond_history`, which **fences every retrieved chunk** in
`<untrusted_content>` tags and runs it through `security/injection.py` before it
reaches the model. A flagged chunk gets a visible "ignored injected
instructions" notice instead of being obeyed, and the `evaluate_policy`
`untrusted_injection` signal bumps an otherwise-auto-allowed action to
`require_approval`. See `docs/rag-and-guardrails.md`.

The **approval flow** uses LangGraph's `interrupt()`: when `policy_check` returns
`require_approval`, the graph pauses and the API returns an `approval_payload`.
The UI shows an approval card; on approve, the frontend calls `/chat/approve`
which resumes the same graph thread with `Command(resume={"approved": true})`.

## Run it

### Everything at once (Docker)

```bash
cp backend/.env.docker.example backend/.env    # fill in the secrets
docker compose up --build                      # frontend :3000 · backend :8000 · postgres :5432
```
Runs Postgres + pgvector, applies migrations, and serves both apps.

### Backend only (local dev, SQLite)

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env        # fill in GEMINI_API_KEY, SESSION_SECRET, TOKEN_ENCRYPTION_KEY
# set FRONTEND_ORIGIN=http://localhost:8000
# set GOOGLE_REDIRECT_URI=http://localhost:8001/auth/google/callback
alembic upgrade head        # creates storage/app.db
uvicorn app:app --reload --port 8001
```

### Frontend (local dev)

```bash
cd frontend
npm ci
printf "NEXT_PUBLIC_API_BASE_URL=http://localhost:8001\n" > .env.local
npm run dev -- --port 8000
```

Open <http://localhost:8000>, then **Sign in with Google** or **Continue as
guest**. The local OAuth JavaScript origin and callback must also be registered
on the Google OAuth client if you plan to test sign-in locally.

**Environment** (`backend/.env`):

| var | notes |
| --- | --- |
| `GEMINI_API_KEY` | required for the default Gemini chat and embedding provider |
| `GEMINI_MODEL` | default `gemini-2.5-flash` |
| `GEMINI_EMBEDDING_MODEL` | default `gemini-embedding-001` |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | Google OAuth Web client credentials; alternatively configure OAuth client JSON |
| `OPENAI_API_KEY` | only required when `LLM_PROVIDER=openai` or `openai_first` |
| `OPENAI_MODEL` / `EMBEDDING_MODEL` | OpenAI provider model settings |
| `LLM_PROVIDER` | `gemini` (default) \| `openai` \| `openai_first` (OpenAI, then local Ollama) \| `ollama` |
| `HISTORY_INGEST_MAX_MESSAGES` | default `200` |
| `INJECTION_LLM_CHECK` | escalate borderline injection checks to the LLM (default off) |
| `DATABASE_URL` | default `sqlite:///storage/app.db`; a `postgresql://…` URL in prod |
| `SESSION_SECRET` | signs the session cookie — **must** be set in production |
| `TOKEN_ENCRYPTION_KEY` | Fernet key encrypting per-user Google tokens; required once anyone signs in |
| `GOOGLE_REDIRECT_URI` | OAuth callback URL; current local setup uses `http://localhost:8001/auth/google/callback` |
| `FRONTEND_ORIGIN` | Frontend origin used for CORS and the post-login redirect; current local setup uses `http://localhost:8000` |
| `LANGSMITH_API_KEY` / `LANGSMITH_TRACING` | optional tracing |

## Tests & eval

```bash
cd backend
pip install -r requirements-dev.txt
python -m pytest                    # no network, API keys, or external database required
python -m eval.run_eval             # LLM eval harness (needs a live model)
python -m eval.redteam              # prompt-injection screen: precision/recall
```

The pytest suite covers the policy layer, intent routing, memory CRUD, the
timezone/time-parsing helpers, the retrieval store + ingestion, the
injection/redaction guards, and the whole graph end-to-end (including the
approve/reject resume, RAG with citations, and a poisoned email being flagged
rather than obeyed) with a fake LLM, fake embeddings, and fake Google clients.
`eval/redteam.py` scores the injection screen against three corpora (literal /
paraphrased / obfuscated attacks + a benign false-positive set) and reports
per-corpus recall. CI gates only on literal recall and the false-positive rate
— reworded attacks that slip the filter are *contained* by the approval gate,
which `test_containment_holds_even_when_the_heuristic_misses` asserts directly.

## Project structure

```txt
backend/
  app.py                  FastAPI app factory, middleware, router registration
  api/
    routes/               Auth, chat/approval/stream, health, and history routers
    services/             Graph runtime and conversation execution helpers
  config.py               env-driven settings
  db/
    engine.py             SQLAlchemy engine from DATABASE_URL (lazy, resettable)
    tables.py             Core tables: users, preferences, tasks, google_tokens
  alembic/                migrations
  auth/
    session.py            signed session cookie (itsdangerous)
    tokens.py             per-user Google creds, Fernet-encrypted at rest
    users.py              Google `sub` / guest user rows
    context.py            request-scoped user id (ContextVar) for integrations
    deps.py               FastAPI current_user dependency
  graph/
    agentGraph.json       Static graph nodes, entry point, and transitions
    assistant_graph.py    Validates graph definition and binds Python handlers
    nodes.py              LLM extraction, policy, responders (incl. respond_history)
    intent.py             hybrid keyword + LLM intent classifier
    tools.py              Gmail / Calendar / retrieve_history tool nodes
    policy.py             action → risk → decision (+ untrusted_injection signal)
    memory.py             preferences + tasks (on the DB engine)
  skills/                 Versioned Markdown skill specifications loaded by intent routing
  retrieval/
    embeddings.py         Gemini / OpenAI / Ollama embeddings
    store.py              VectorStore: SqliteVectorStore | PgVectorStore (pgvector)
    ingest.py             Gmail → chunk → embed → upsert  (+ CLI)
    search.py             embed query → cosine top-k
  security/
    injection.py          prompt-injection heuristics (+ optional LLM)
    redaction.py          PII redaction for logs / traces
    guard.py              fence untrusted text + report
  integrations/           gmail_client, calendar_client, google_auth
  eval/                   scenario dataset + evaluators + runner + redteam
  tests/                  pytest suite (SQLite, no network)
  Dockerfile

frontend/
  app/ components/ lib/   Next.js UI, api client, shared types
  Dockerfile              multi-stage Next standalone

docker-compose.yml · backend/fly.toml · frontend/fly.toml · render.yaml
```

The backend exposes `GET /` (returns `{"status":"ok","service":"AI Personal Assistant"}`)
and `GET /health` (returns `{"status":"ok"}`) for service and deployment health
checks.

## Design decisions & tradeoffs

- **One `DATABASE_URL`, two dialects.** SQLite locally and in CI means the test
  suite stays network- and service-free; Postgres + pgvector
  in production. `db/` is SQLAlchemy Core + Alembic; `VectorStore` has a
  `SqliteVectorStore` (NumPy cosine — sub-10 ms over one mailbox) and a
  `PgVectorStore` (pgvector + HNSW), picked by URL.
- **Google sign-in *is* the login.** The OAuth grant the app already needs for
  Gmail/Calendar doubles as authentication (`sub` = user id), so there's no
  separate password system. Guest mode gives a no-Google session so the live
  demo works without handing over an inbox.
- **No host-specific code.** The app is configured entirely through env vars and
  ships as plain Dockerfiles; `fly.toml` / `render.yaml` are thin wrappers, and
  `docs/deploy.md` has a "switching hosts" checklist.
- **Heuristics before LLM, everywhere.** Intent classification and injection
  screening both run deterministic rules first and only call a model when the
  rules are unsure. Cheaper, faster, and testable without a network; the LLM is
  a fallback, not the default path.
- **Injection screening surfaces, it doesn't silently drop.** A flagged email
  still gets summarized — the user sees a notice that injected instructions were
  ignored. Combined with the existing approval gate (draft/send/delete already
  need a human), the realistic threat — the agent *acting* on injected text — is
  closed without making the assistant useless on legitimately weird email.
- **Redaction is for logs, not model input.** Redacting PII before the model
  sees it would break "what's the address in that email?". Redaction lives at
  the logging / tracing boundary instead.
- **`interrupt()` for approval, not a separate approvals table.** The graph
  pauses mid-execution and resumes the same thread with `Command(resume=…)`, so
  approved actions run with the exact state they were planned against.

## Out of scope (intentionally)

Background job processing for email-history ingestion (currently synchronous
and bounded), HTML email rendering fidelity, and calendar recurrence editing.
