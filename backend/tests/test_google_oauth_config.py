import pytest

from config import _validate_production_url, settings
from integrations import google_auth


def test_google_oauth_supports_separate_client_id_and_secret(monkeypatch):
    monkeypatch.setattr(settings, "google_client_id", "client-id")
    monkeypatch.setattr(settings, "google_client_secret", "client-secret")
    monkeypatch.setattr(settings, "google_client_secret_json", None)

    config = google_auth._get_client_config()

    assert config["web"]["client_id"] == "client-id"
    assert config["web"]["client_secret"] == "client-secret"
    assert config["web"]["token_uri"] == "https://oauth2.googleapis.com/token"


def test_google_oauth_rejects_partial_separate_credentials(monkeypatch):
    monkeypatch.setattr(settings, "google_client_id", "client-id")
    monkeypatch.setattr(settings, "google_client_secret", None)
    monkeypatch.setattr(settings, "google_client_secret_json", None)

    with pytest.raises(ValueError, match="Both GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET"):
        google_auth._get_client_config()


def test_production_oauth_urls_accept_deployed_https_urls():
    _validate_production_url(
        "FRONTEND_ORIGIN",
        "https://mailaiagentmcp.netlify.app",
    )
    _validate_production_url(
        "GOOGLE_REDIRECT_URI",
        "https://mailaiagentmcp.netlify.app/api/auth/google/callback",
        expected_path="/api/auth/google/callback",
        frontend_origin="https://mailaiagentmcp.netlify.app",
    )


@pytest.mark.parametrize(
    ("name", "url", "expected_path", "frontend_origin"),
    [
        ("FRONTEND_ORIGIN", "http://localhost:8000", None, None),
        ("FRONTEND_ORIGIN", "https://localhost:8000", None, None),
        ("FRONTEND_ORIGIN", "https://192.168.1.10", None, None),
        ("FRONTEND_ORIGIN", "https://app.example.com/login", None, None),
        (
            "GOOGLE_REDIRECT_URI",
            "http://mailaiagentmcp.netlify.app/api/auth/google/callback",
            "/api/auth/google/callback",
            "https://mailaiagentmcp.netlify.app",
        ),
        (
            "GOOGLE_REDIRECT_URI",
            "https://mailaiagentmcp.netlify.app/",
            "/api/auth/google/callback",
            "https://mailaiagentmcp.netlify.app",
        ),
        (
            "GOOGLE_REDIRECT_URI",
            "https://mailify-zk56.onrender.com/api/auth/google/callback",
            "/api/auth/google/callback",
            "https://mailaiagentmcp.netlify.app",
        ),
    ],
)
def test_production_oauth_urls_reject_local_or_invalid_urls(
    name,
    url,
    expected_path,
    frontend_origin,
):
    with pytest.raises(RuntimeError, match=f"{name} must"):
        _validate_production_url(
            name,
            url,
            expected_path=expected_path,
            frontend_origin=frontend_origin,
        )
