# * ==============================================================================
# *                    Tests: VisionLLMOCRClient
# * ==============================================================================
# ? Ollama در همه این تست‌ها با monkeypatch روی requests.post کاملاً Mock شده -
# ? هیچ تماس شبکه‌ای واقعی رخ نمی‌دهد. این دقیقاً همان الگویی است که برای
# ? FakeLLMClient/OllamaProvider (تست‌های Grading) هم استفاده شده، با این تفاوت
# ? که اینجا مستقیماً سطح requests.post را جعل می‌کنیم چون VisionLLMOCRClient
# ? از LLMClient/OllamaProvider استفاده نمی‌کند (طبق طراحی مستقل این کلاس).

import json

import pytest
import requests

from ocr.vision_llm_ocr_client import VisionLLMOCRClient


class _FakeResponse:
    """? جایگزین requests.Response - فقط دو متد/فیلدی که این کلاینت استفاده می‌کند."""

    def __init__(self, payload: dict, status_code: int = 200) -> None:
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.exceptions.HTTPError(f"HTTP {self.status_code}")

    def json(self) -> dict:
        return self._payload


@pytest.fixture()
def client() -> VisionLLMOCRClient:
    return VisionLLMOCRClient(model="llava", base_url="http://fake-ollama:11434")


def _ollama_response(ocr_json_payload: dict) -> dict:
    """? شبیه‌سازی پاسخ واقعی Ollama: {"response": "<متن تولیدشده توسط مدل>"}"""
    return {"response": json.dumps(ocr_json_payload, ensure_ascii=False)}


def test_parses_lines_with_confidence_from_model_response(client, monkeypatch):
    fake_payload = _ollama_response(
        {"lines": [{"text": "تهران", "confidence": 92}, {"text": "9.81", "confidence": 88}]}
    )
    monkeypatch.setattr(requests, "post", lambda *a, **kw: _FakeResponse(fake_payload))

    result = client.extract_text(b"fake-image-bytes")

    assert len(result.lines) == 2
    assert result.lines[0].text == "تهران"
    assert result.lines[0].confidence == 92
    assert result.overall_confidence == pytest.approx(90.0)


def test_model_and_base_url_are_configurable_not_hardcoded(monkeypatch):
    # ! این تست دقیقاً الزام «hard-code نشدن» را تأیید می‌کند: مدل/آدرس واقعاً
    # ! در بدنه درخواست HTTP به همان مقادیری که در constructor داده شده می‌رسند.
    captured = {}

    def fake_post(url, json, timeout):
        captured["url"] = url
        captured["model"] = json["model"]
        return _FakeResponse(_ollama_response({"lines": []}))

    monkeypatch.setattr(requests, "post", fake_post)

    custom_client = VisionLLMOCRClient(model="qwen2-vl-custom", base_url="http://my-server:9999")
    custom_client.extract_text(b"fake-image-bytes")

    assert captured["model"] == "qwen2-vl-custom"
    assert captured["url"] == "http://my-server:9999/api/generate"


def test_low_confidence_from_model_is_preserved_not_overridden(client, monkeypatch):
    # ? دقیقاً الزام ۹: وقتی مدل خودش می‌گوید مطمئن نیست (confidence پایین)،
    # ! این کلاینت هرگز آن را "بهبود" یا نادیده نمی‌گیرد - همان‌طور که هست
    # ! به لایه بالاتر (AnswerSheetExtractor/ConfidenceEngine) می‌رسد.
    fake_payload = _ollama_response(
        {"lines": [{"text": "حدس نامطمئن از دست‌خط بد", "confidence": 15}]}
    )
    monkeypatch.setattr(requests, "post", lambda *a, **kw: _FakeResponse(fake_payload))

    result = client.extract_text(b"fake-image-bytes")

    assert result.lines[0].confidence == 15
    assert result.overall_confidence == 15


def test_empty_lines_from_model_returns_empty_result(client, monkeypatch):
    monkeypatch.setattr(
        requests, "post", lambda *a, **kw: _FakeResponse(_ollama_response({"lines": []}))
    )
    result = client.extract_text(b"fake-image-bytes")
    assert result.lines == []
    assert result.overall_confidence == 0


def test_blank_text_lines_are_filtered_out(client, monkeypatch):
    fake_payload = _ollama_response(
        {"lines": [{"text": "   ", "confidence": 80}, {"text": "پاسخ واقعی", "confidence": 70}]}
    )
    monkeypatch.setattr(requests, "post", lambda *a, **kw: _FakeResponse(fake_payload))

    result = client.extract_text(b"fake-image-bytes")

    assert len(result.lines) == 1
    assert result.lines[0].text == "پاسخ واقعی"


def test_connection_error_returns_empty_result_not_exception(client, monkeypatch):
    def raise_connection_error(*args, **kwargs):
        raise requests.exceptions.ConnectionError("Simulated Ollama connection failure")

    monkeypatch.setattr(requests, "post", raise_connection_error)

    # ! نباید Exception بیرون بدهد - باید یک نتیجه خالی/کم‌اعتماد برگرداند
    result = client.extract_text(b"fake-image-bytes")

    assert result.lines == []
    assert result.overall_confidence == 0


def test_invalid_json_response_returns_empty_result_not_exception(client, monkeypatch):
    fake_payload = {"response": "این یک پاسخ نامعتبر است، نه JSON"}
    monkeypatch.setattr(requests, "post", lambda *a, **kw: _FakeResponse(fake_payload))

    result = client.extract_text(b"fake-image-bytes")

    assert result.lines == []
    assert result.overall_confidence == 0


def test_http_error_status_returns_empty_result_not_exception(client, monkeypatch):
    monkeypatch.setattr(requests, "post", lambda *a, **kw: _FakeResponse({}, status_code=500))
    result = client.extract_text(b"fake-image-bytes")
    assert result.lines == []
    assert result.overall_confidence == 0


def test_confidence_is_clamped_to_valid_range(client, monkeypatch):
    # ! دفاعی: اگر مدل عددی خارج از بازه منطقی (مثلاً ۱۵۰ یا منفی) بدهد
    fake_payload = _ollama_response(
        {"lines": [{"text": "پاسخ عجیب", "confidence": 150}]}
    )
    monkeypatch.setattr(requests, "post", lambda *a, **kw: _FakeResponse(fake_payload))

    result = client.extract_text(b"fake-image-bytes")
    assert result.lines[0].confidence == 100.0
