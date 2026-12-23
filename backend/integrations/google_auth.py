import json
import logging
from pathlib import Path

from google.auth.transport.requests import Request as GoogleAuthRequest
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow

from config import settings

logger = logging.getLogger("ai_assistant.google_auth")

SCOPES = [
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/userinfo.profile",
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/calendar",
]


def _get_client_config() -> dict:
    if settings.google_client_id or settings.google_client_secret:
        if not settings.google_client_id or not settings.google_client_secret:
            raise ValueError(
                "Both GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET must be configured."
            )
        return {
            "web": {
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "redirect_uris": [settings.google_redirect_uri],
            }
        }

    if settings.google_client_secret_json:
        raw_config = json.loads(settings.google_client_secret_json)
    else:
        with Path(settings.google_client_secrets_file).open(encoding="utf-8") as file:
            raw_config = json.load(file)

    if not isinstance(raw_config, dict):
        raise ValueError("Google OAuth client credentials must be a JSON object.")
    client_config = raw_config.get("web") or raw_config.get("installed")
    if not isinstance(client_config, dict):
        raise ValueError("Google OAuth JSON must contain a 'web' or 'installed' client.")
    if not client_config.get("client_id") or not client_config.get("client_secret"):
        raise ValueError("Google OAuth client JSON must include client_id and client_secret.")
    return {"web": client_config}


def create_flow(state: str | None = None) -> Flow:
    return Flow.from_client_config(
        _get_client_config(),
        scopes=SCOPES,
        redirect_uri=settings.google_redirect_uri,
        state=state,
    )


def client_id() -> str:
    return _get_client_config()["web"]["client_id"]


def save_tokens(creds: Credentials) -> None:
    """Legacy single-user token file (used when there is no authenticated user)."""
    token_path = Path(settings.tokens_file)
    token_path.parent.mkdir(parents=True, exist_ok=True)
    token_path.write_text(creds.to_json())


def _load_legacy_file_tokens() -> Credentials | None:
    token_path = Path(settings.tokens_file)
    if not token_path.exists():
        return None

    creds = Credentials.from_authorized_user_info(json.loads(token_path.read_text()), SCOPES)
    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(GoogleAuthRequest())
            save_tokens(creds)
            logger.info("refreshed legacy Google access token")
        except Exception:
            logger.exception("failed to refresh legacy Google access token")
            return None
    return creds


def load_tokens(user_id: str | None = None) -> Credentials | None:
    """Resolve Google credentials for the current user.

    Order: explicit `user_id` arg → the request-scoped user (ContextVar) → the
    legacy single-user token file. Guests (`guest:*`) have no Google access.
    """
    if user_id is None:
        from auth.context import get_current_user_id

        user_id = get_current_user_id()

    if user_id and not str(user_id).startswith("guest:"):
        from auth.tokens import load_user_creds

        return load_user_creds(user_id)

    return _load_legacy_file_tokens()
