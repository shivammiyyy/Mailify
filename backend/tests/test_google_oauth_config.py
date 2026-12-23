import pytest

from config import settings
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
