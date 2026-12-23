import ipaddress
import os
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv
from pydantic import BaseModel

BASE_DIR = Path(__file__).resolve().parent
STORAGE_DIR = BASE_DIR / "storage"
STORAGE_DIR.mkdir(exist_ok=True)

# Load backend/.env if present. Real environment variables still win.
load_dotenv(BASE_DIR / ".env")


class Settings(BaseModel):
    app_name: str = "AI Personal Assistant"
    app_env: str = os.getenv("APP_ENV", "development")

    # Signs the OAuth session cookie. MUST be set in any non-dev environment.
    session_secret: str = os.getenv("SESSION_SECRET", "dev-only-insecure-session-secret")

    log_level: str = os.getenv("LOG_LEVEL", "INFO")

    openai_api_key: str | None = os.getenv("OPENAI_API_KEY")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
    embedding_model: str = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
    gemini_api_key: str | None = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    gemini_embedding_model: str = os.getenv(
        "GEMINI_EMBEDDING_MODEL", "gemini-embedding-001"
    )

    llm_provider: str = os.getenv("LLM_PROVIDER", "gemini").lower()
    ollama_model: str = os.getenv("OLLAMA_MODEL", "llama3.1")
    ollama_embedding_model: str = os.getenv("OLLAMA_EMBEDDING_MODEL", "nomic-embed-text")

    # Escalate borderline prompt-injection checks to the LLM (off by default:
    # heuristics are deterministic and free).
    injection_llm_check: bool = os.getenv("INJECTION_LLM_CHECK", "").lower() in {"1", "true", "yes"}

    # Retrieval over email history.
    history_index_db_file: str = str(STORAGE_DIR / "history_index.db")
    history_ingest_max_messages: int = int(os.getenv("HISTORY_INGEST_MAX_MESSAGES", "200"))
    history_ingest_query: str = os.getenv("HISTORY_INGEST_QUERY", "newer_than:180d")

    langsmith_tracing: str | None = os.getenv("LANGSMITH_TRACING")
    langsmith_api_key: str | None = os.getenv("LANGSMITH_API_KEY")
    langsmith_project: str | None = os.getenv("LANGSMITH_PROJECT", "ai-personal-assistant")

    google_client_secrets_file: str = os.getenv(
        "GOOGLE_CLIENT_SECRETS_FILE",
        str(BASE_DIR / "client_secret.json"),
    )
    google_client_secret_json: str | None = os.getenv("GOOGLE_CLIENT_SECRET_JSON")
    google_client_id: str | None = os.getenv("GOOGLE_CLIENT_ID")
    google_client_secret: str | None = os.getenv("GOOGLE_CLIENT_SECRET")

    google_redirect_uri: str = os.getenv(
        "GOOGLE_REDIRECT_URI",
        "http://localhost:8000/auth/google/callback",
    )

    frontend_origin: str = os.getenv(
        "FRONTEND_ORIGIN",
        "http://localhost:3000",
    ).strip().rstrip("/")

    # Relational store (users, preferences, tasks, google tokens). SQLite for
    # local/dev/tests; a postgresql:// URL in production.
    database_url: str = os.getenv("DATABASE_URL", f"sqlite:///{STORAGE_DIR / 'app.db'}")

    # Encrypts per-user Google tokens at rest. Generate:
    #   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    token_encryption_key: str | None = os.getenv("TOKEN_ENCRYPTION_KEY")

    tokens_file: str = str(STORAGE_DIR / "tokens.json")  # legacy single-user fallback
    memory_db_file: str = str(STORAGE_DIR / "memory.db")  # legacy; unused after DB migration

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith(("postgres://", "postgresql://", "postgresql+"))

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() in {"production", "prod"}


settings = Settings()


def _validate_production_url(
    name: str,
    value: str,
    expected_path: str | None = None,
    frontend_origin: str | None = None,
) -> None:
    parsed = urlsplit(value)
    hostname = parsed.hostname
    is_loopback = False
    if hostname:
        try:
            address = ipaddress.ip_address(hostname)
            is_loopback = not address.is_global
        except ValueError:
            is_loopback = hostname.lower() == "localhost" or hostname.lower().endswith(
                ".localhost"
            )

    valid_path = parsed.path in {"", "/"} if expected_path is None else parsed.path == expected_path
    frontend = urlsplit(frontend_origin or settings.frontend_origin)
    same_callback_origin = (
        parsed.hostname == frontend.hostname
        and (parsed.port or 443) == (frontend.port or 443)
    )
    if (
        parsed.scheme != "https"
        or not hostname
        or is_loopback
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or not valid_path
    ):
        expected = (
            "an HTTPS origin"
            if expected_path is None
            else f"an HTTPS URL on the frontend host with path {expected_path}"
        )
        raise RuntimeError(
            f"{name} must be {expected} for a public production host; "
            "localhost URLs are only valid in development."
        )
    if name == "GOOGLE_REDIRECT_URI" and not same_callback_origin:
        raise RuntimeError(
            "GOOGLE_REDIRECT_URI must use the same public host and port as "
            "FRONTEND_ORIGIN so the browser receives the session cookie."
        )


if settings.llm_provider not in {"gemini", "openai", "openai_first", "ollama"}:
    raise RuntimeError(f"Unsupported LLM_PROVIDER: {settings.llm_provider}")

if settings.is_production and (
    not settings.session_secret
    or settings.session_secret == "dev-only-insecure-session-secret"
    or len(settings.session_secret) < 32
):
    raise RuntimeError(
        "SESSION_SECRET must be set to a random value of at least 32 characters in production."
    )

if settings.is_production:
    _validate_production_url("FRONTEND_ORIGIN", settings.frontend_origin)
    _validate_production_url(
        "GOOGLE_REDIRECT_URI",
        settings.google_redirect_uri,
        expected_path="/api/auth/google/callback",
        frontend_origin=settings.frontend_origin,
    )

    if settings.llm_provider == "gemini" and not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY must be configured for the Gemini provider.")
    if settings.llm_provider in {"openai", "openai_first"} and not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY must be configured for the selected provider.")
    if not settings.token_encryption_key:
        raise RuntimeError("TOKEN_ENCRYPTION_KEY must be configured in production.")

    has_google_pair = bool(settings.google_client_id and settings.google_client_secret)
    has_google_json = bool(settings.google_client_secret_json)
    has_google_file = Path(settings.google_client_secrets_file).is_file()
    if not (has_google_pair or has_google_json or has_google_file):
        raise RuntimeError(
            "Configure Google OAuth using GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET, "
            "GOOGLE_CLIENT_SECRET_JSON, or GOOGLE_CLIENT_SECRETS_FILE."
        )