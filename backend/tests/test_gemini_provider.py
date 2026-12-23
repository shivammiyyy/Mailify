from graph import intent
from llm import client
from retrieval import embeddings


class FakeModel:
    def with_structured_output(self, schema):
        return self

    def invoke(self, prompt):
        return {"prompt": prompt}


class FakeTextResponse:
    content = "Gemini response"


class FakeTextModel:
    def invoke(self, prompt):
        return FakeTextResponse()


def test_gemini_provider_handles_structured_output(monkeypatch):
    monkeypatch.setattr(client.settings, "llm_provider", "gemini")
    monkeypatch.setattr(client, "_get_gemini_llm", FakeModel)

    result = client.invoke_structured_with_fallback(dict, "test prompt")

    assert result == {"prompt": "test prompt"}


def test_gemini_provider_handles_text_output(monkeypatch):
    monkeypatch.setattr(client.settings, "llm_provider", "gemini")
    monkeypatch.setattr(client, "_get_gemini_llm", FakeTextModel)

    assert client.invoke_text_with_fallback("test prompt") == "Gemini response"


def test_gemini_embedding_uses_store_dimension(monkeypatch):
    from langchain_google_genai import GoogleGenerativeAIEmbeddings

    captured = {}

    class FakeEmbeddings:
        def __init__(self, **kwargs):
            captured.update(kwargs)

        def embed_documents(self, texts):
            return [[0.0] * embeddings.EMBEDDING_DIM for _ in texts]

        def embed_query(self, text):
            return [0.0] * embeddings.EMBEDDING_DIM

    monkeypatch.setattr(
        "langchain_google_genai.GoogleGenerativeAIEmbeddings", FakeEmbeddings
    )
    monkeypatch.setattr(embeddings.settings, "llm_provider", "gemini")
    monkeypatch.setattr(embeddings.settings, "gemini_api_key", "test-key")
    embeddings._gemini_embedder.cache_clear()
    try:
        result = embeddings.embed_texts(["hello"])
    finally:
        embeddings._gemini_embedder.cache_clear()
        monkeypatch.setattr(
            "langchain_google_genai.GoogleGenerativeAIEmbeddings",
            GoogleGenerativeAIEmbeddings,
        )

    assert len(result[0]) == embeddings.EMBEDDING_DIM
    assert captured["output_dimensionality"] == embeddings.EMBEDDING_DIM
    assert captured["google_api_key"] == "test-key"


def test_gemini_key_missing_fails_clearly(monkeypatch):
    monkeypatch.setattr(client.settings, "llm_provider", "gemini")
    monkeypatch.setattr(client.settings, "gemini_api_key", None)

    try:
        client._get_gemini_llm()
    except ValueError as exc:
        assert "GEMINI_API_KEY" in str(exc)
    else:
        raise AssertionError("Gemini must require its API key")


def test_gemini_classifier_uses_the_skill_catalog(monkeypatch):
    monkeypatch.setattr(intent, "_llm_intent", lambda message: "calendar_today")

    intent_name, action_type = intent.classify_intent("Tell me about something")

    assert intent_name == "calendar_today"
    assert action_type == intent.INTENT_TO_ACTION["calendar_today"]
