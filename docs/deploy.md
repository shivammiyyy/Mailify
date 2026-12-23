# Deploying

The app is a plain two-container stack (FastAPI + Next.js) plus Postgres. There
is **no host-specific code** — everything is configured through env vars, so the
same images run on Fly, Render, Railway, a VPS with `docker compose`, or
anything else that runs a container. Fly is the reference host below.

## What you need first

1. **Google OAuth client** (Google Cloud Console → APIs & Services → Credentials
   → OAuth client ID → Web application). Register the frontend origin and the
   exact callback URI below. Keep the Google client ID and client secret for
   backend-only configuration.
2. **Gemini API key** from Google AI Studio.
3. Two generated secrets:
   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(48))"          # SESSION_SECRET
   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"  # TOKEN_ENCRYPTION_KEY
   ```

## Local (docker compose)

```bash
cp backend/.env.docker.example backend/.env   # fill in the secrets above
docker compose up --build
# frontend  http://localhost:3000
# backend   http://localhost:8000
```
Add `http://localhost:8000/auth/google/callback` as an authorized redirect URI
on the OAuth client. The backend container runs `alembic upgrade head` on start.

## Netlify frontend + Render backend

For the deployed frontend at `https://mailaiagentmcp.netlify.app` and backend
at `https://mailify-zk56.onrender.com`, configure the Google OAuth Web client:

- Authorized JavaScript origin:
  `https://mailaiagentmcp.netlify.app`
- Authorized redirect URI:
  `https://mailaiagentmcp.netlify.app/api/auth/google/callback`

Set these Render backend variables:

```text
FRONTEND_ORIGIN=https://mailaiagentmcp.netlify.app
GOOGLE_REDIRECT_URI=https://mailaiagentmcp.netlify.app/api/auth/google/callback
```

The Netlify `/api/*` rewrite in `frontend/netlify.toml` proxies requests to the
Render backend. Set the Netlify build variable
`NEXT_PUBLIC_API_BASE_URL=/api`. The frontend, OAuth callback, and browser API
requests then share one site origin, so the session cookie is first-party
instead of relying on browser support for third-party cookies. When changing
the Render backend hostname, update the Netlify proxy target and redeploy.

## Fly.io

```bash
# --- backend ---
cd backend
fly launch --no-deploy --copy-config --name ai-assistant-backend
fly postgres create --name ai-assistant-db --region sjc --vm-memory 512
fly postgres attach ai-assistant-db          # sets DATABASE_URL

fly secrets set \
  GEMINI_API_KEY=... \
  SESSION_SECRET=... \
  TOKEN_ENCRYPTION_KEY=... \
  GOOGLE_CLIENT_ID=... \
  GOOGLE_CLIENT_SECRET=... \
  FRONTEND_ORIGIN=https://ai-assistant-frontend.fly.dev \
  GOOGLE_REDIRECT_URI=https://ai-assistant-backend.fly.dev/auth/google/callback

fly deploy

# --- frontend ---
cd ../frontend
# set build.args.NEXT_PUBLIC_API_BASE_URL in fly.toml to the backend URL first
fly launch --no-deploy --copy-config --name ai-assistant-frontend
fly deploy
```

Finally, in the Google Cloud console add
`https://ai-assistant-backend.fly.dev/auth/google/callback` as an authorized
redirect URI.

`pgvector` ships in Fly Postgres 16+; `PgVectorStore.init()` runs
`CREATE EXTENSION IF NOT EXISTS vector` on first use.

## Switching hosts

Nothing in `backend/` or `frontend/` references Fly. To move:

1. Stand up Postgres 16+ **with the `vector` extension available** on the new host.
2. Give the backend container these env vars: `DATABASE_URL`, `GEMINI_API_KEY`,
   `SESSION_SECRET`, `TOKEN_ENCRYPTION_KEY`, `GOOGLE_CLIENT_ID`,
   `GOOGLE_CLIENT_SECRET`,
   `FRONTEND_ORIGIN`, `GOOGLE_REDIRECT_URI`, `APP_ENV=production`.
3. Build the frontend image with `--build-arg NEXT_PUBLIC_API_BASE_URL=<backend url>`.
4. Run `alembic upgrade head` once (release/pre-deploy hook, or the compose
   `command`).
5. Update the OAuth redirect URI in Google Cloud.

`render.yaml` in the repo root is a Render blueprint doing exactly this — it's
the only file that differs between hosts.

## Notes

- Free-tier machines scale to zero; the first request after idle cold-starts in
  a few seconds. Set `min_machines_running = 1` to keep it warm.
- Conversation state (LangGraph checkpoints), preferences, tasks, encrypted
  Google tokens, and email-history vectors all live in the one Postgres
  database — back that up, not the containers.
- `fly postgres create`'s default VM is 256MB, which is too tight once the
  backend actually connects (`app.py` runs `create_all()` at import time,
  before serving any traffic) — it stopped itself under real load in
  testing. Sized at `--vm-memory 512` above; if you skip that flag and hit
  the same thing, `fly machine update <id> --vm-memory 512 --app <db-app>`
  then `fly machine start <id> --app <db-app>` fixes it without recreating
  the cluster.
