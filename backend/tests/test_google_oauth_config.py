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
        "https://mailify-zk56.onrender.com/auth/google/callback",
        expected_path="/auth/google/callback",
    )


@pytest.mark.parametrize(
    ("name", "url", "expected_path"),
    [
        ("FRONTEND_ORIGIN", "http://localhost:8000", None),
        ("FRONTEND_ORIGIN", "https://localhost:8000", None),
        ("FRONTEND_ORIGIN", "https://192.168.1.10", None),
        ("FRONTEND_ORIGIN", "https://app.example.com/login", None),
        (
            "GOOGLE_REDIRECT_URI",
            "http://api.example.com/auth/google/callback",
            "/auth/google/callback",
        ),
        (
            "GOOGLE_REDIRECT_URI",
            "https://api.example.com/",
            "/auth/google/callback",
        ),
    ],
)
def test_production_oauth_urls_reject_local_or_invalid_urls(name, url, expected_path):
    with pytest.raises(RuntimeError, match=f"{name} must be"):
        _validate_production_url(name, url, expected_path=expected_path)
