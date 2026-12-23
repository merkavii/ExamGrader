# * ==============================================================================
# *            Tests: AI Model Registry, Providers & Plan Gating
# * ==============================================================================

from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
import pytest

from ai.model_registry import (
    ModelAccessError,
    clear_probe_cache,
    is_unrestricted_user,
    list_available_models,
    normalize_plan,
    resolve_model_client,
)
from ai.ollama_provider import OllamaProvider
from ai.providers import GeminiProvider, OpenAICompatibleProvider
from app.main import app
from config.settings import Settings


@pytest.fixture(autouse=True)
def _reset_cache() -> None:
    clear_probe_cache()


def _fake_settings(**overrides) -> Settings:
    defaults = dict(
        gemini_api_key="test-gemini",
        deepseek_api_key="test-deepseek",
        groq_api_key="test-groq",
        kilo_api_key="test-kilo",
        ai_admin_usernames=["alireza"],
    )
    defaults.update(overrides)
    return Settings(**defaults)


def _mock_response(ok: bool = True, status_code: int = 200, json_data: dict | None = None):
    resp = MagicMock()
    resp.ok = ok
    resp.status_code = status_code
    resp.json.return_value = json_data or {}
    return resp


def test_normalize_plan_and_unrestricted_user() -> None:
    settings = _fake_settings()
    assert normalize_plan("pro") == "pro"
    assert normalize_plan("school") == "school"
    assert normalize_plan("invalid") == "free"
    assert normalize_plan(None) == "free"

    assert is_unrestricted_user("alireza", settings) is True
    assert is_unrestricted_user("AliReza", settings) is True
    assert is_unrestricted_user("other_teacher", settings) is False
    assert is_unrestricted_user(None, settings) is False


def test_list_models_gating_and_deepseek_zero_balance() -> None:
    settings = _fake_settings()

    def fake_get(url: str, headers=None, timeout=5):
        if "/api/tags" in url:
            return _mock_response(json_data={"models": [{"name": "qwen2.5:7b"}]})
        if "generativelanguage.googleapis.com" in url:
            return _mock_response(
                json_data={
                    "models": [
                        {
                            "name": "models/gemini-flash-lite-latest",
                            "supportedGenerationMethods": ["generateContent"],
                        },
                        {
                            "name": "models/gemini-3-flash-preview",
                            "supportedGenerationMethods": ["generateContent"],
                        },
                    ]
                }
            )
        if "api.groq.com" in url:
            return _mock_response(
                json_data={"data": [{"id": "qwen/qwen3.8-27b"}, {"id": "openai/gpt-oss-120b"}]}
            )
        if "api.kilo.ai" in url:
            return _mock_response(
                json_data={"data": [{"id": "kilo-auto/free"}]}
            )
        if "/user/balance" in url:
            return _mock_response(json_data={"is_available": False, "balance_infos": []})
        return _mock_response(ok=False, status_code=404)

    with patch("ai.model_registry.requests.get", side_effect=fake_get):
        free_res = list_available_models(settings, username="teacher2", requested_plan="free", refresh=True)
        by_id = {m.id: m for m in free_res.models}

        assert free_res.effective_plan == "free"
        assert free_res.is_unrestricted is False
        assert by_id["groq:qwen/qwen3.8-27b"].available is True
        assert by_id["groq:qwen/qwen3.8-27b"].allowed is True
        assert by_id["groq:openai/gpt-oss-120b"].available is True
        assert by_id["groq:openai/gpt-oss-120b"].allowed is False
        assert by_id["deepseek:deepseek-flash"].available is False
        assert "موجودی" in (by_id["deepseek:deepseek-flash"].reason or "")
        assert by_id["ollama:qwen2.5:7b"].available is True
        assert by_id["ollama:qwen2.5:3b"].available is False

        admin_res = list_available_models(settings, username="alireza", requested_plan="free", refresh=False)
        admin_by_id = {m.id: m for m in admin_res.models}
        assert admin_res.is_unrestricted is True
        assert admin_res.effective_plan == "school"
        assert admin_by_id["groq:openai/gpt-oss-120b"].allowed is True
        assert admin_by_id["gemini:gemini-3-flash-preview"].allowed is True


def test_resolve_model_client_enforces_plan_and_creates_providers() -> None:
    settings = _fake_settings()

    with pytest.raises(ModelAccessError) as exc:
        resolve_model_client(
            "gemini:gemini-3-flash-preview",
            settings,
            username="teacher2",
            requested_plan="free",
        )
    assert exc.value.status_code == 403

    client_gem, _ = resolve_model_client(
        "gemini:gemini-3-flash-preview",
        settings,
        username="alireza",
        requested_plan="free",
    )
    assert isinstance(client_gem, GeminiProvider)

    client_groq, _ = resolve_model_client(
        "groq:qwen/qwen3.8-27b",
        settings,
        username="teacher2",
        requested_plan="free",
    )
    assert isinstance(client_groq, OpenAICompatibleProvider)

    client_ollama, _ = resolve_model_client(
        "ollama:qwen2.5:3b",
        settings,
        username="teacher2",
        requested_plan="free",
    )
    assert isinstance(client_ollama, OllamaProvider)


def test_gemini_and_openai_compatible_providers_parse_responses() -> None:
    gem_resp = _mock_response(
        json_data={"candidates": [{"content": {"parts": [{"text": '{"ok": true}'}]}}]}
    )
    gem_resp.raise_for_status = MagicMock()
    with patch("ai.providers.requests.post", return_value=gem_resp) as mock_post:
        out = GeminiProvider("gemini-flash-lite-latest", "secret").complete("hi")
        assert out == '{"ok": true}'
        assert mock_post.call_args.kwargs["headers"]["x-goog-api-key"] == "secret"

    oai_resp = _mock_response(
        json_data={"choices": [{"message": {"content": '{"ok": true}'}}]}
    )
    oai_resp.raise_for_status = MagicMock()
    with patch("ai.providers.requests.post", return_value=oai_resp) as mock_post:
        out = OpenAICompatibleProvider(
            "qwen/qwen3.8-27b", "secret", "https://api.groq.com/openai/v1"
        ).complete("hi")
        assert out == '{"ok": true}'
        assert mock_post.call_args.kwargs["headers"]["Authorization"] == "Bearer secret"


def test_ai_models_endpoint_returns_registry() -> None:
    fake = _fake_settings(gemini_api_key="", deepseek_api_key="", groq_api_key="", kilo_api_key="")
    with (
        patch("app.routers.ai_assistant.get_settings", return_value=fake),
        patch("ai.model_registry.requests.get", side_effect=Exception("offline")),
    ):
        client = TestClient(app)
        resp = client.get("/ai/models?plan=free&refresh=true")
        assert resp.status_code == 200
        body = resp.json()
        assert body["effective_plan"] == "free"
        assert len(body["models"]) >= 5
