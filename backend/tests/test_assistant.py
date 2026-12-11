from __future__ import annotations

import json
import re

import pytest
from fastapi.testclient import TestClient

from app.chains.assistant import parse_reply_draft
from app.config import Settings
from app.llm.free import FreeChatLLM
from app.main import create_app
from app.services.language import detect_language, normalize_language


class FakeFree:
    """Deterministic stand-in for the free keyless model."""

    provider_name = "pollinations"

    def __init__(self) -> None:
        self.calls: list[dict[str, str]] = []

    def complete(self, system: str, human: str) -> str | None:
        self.calls.append({"system": system, "human": human})
        match = re.search(r"<reply_language>.*?\(([a-z]{2}(?:-[A-Z]{2})?)\)</reply_language>", human)
        code = match.group(1).split("-")[0] if match else "en"
        return json.dumps(
            {
                "reply": f"Generated reply in {code}.",
                "language": code,
                "suggestions": [f"More in {code}?"],
            }
        )


class FailingFree:
    provider_name = "pollinations"

    def complete(self, system: str, human: str) -> str | None:
        del system, human
        return None


class FakeTranslator:
    def __init__(self, value: str | None) -> None:
        self.value = value
        self.calls: list[tuple[str, str]] = []

    def translate(self, text: str, target: str, source: str = "en") -> str | None:
        del source
        self.calls.append((text, target))
        return self.value


@pytest.fixture
def chat_client() -> TestClient:
    settings = Settings(
        environment="test",
        llm_provider="mock",
        free_assistant_enabled=True,
        translation_enabled=False,
    )
    app = create_app(settings)
    app.state.assistant_service.free = FakeFree()
    with TestClient(app) as client:
        yield client


def _chat(
    client: TestClient,
    content: str,
    language: str | None = None,
    context: dict | None = None,
):
    payload: dict = {"messages": [{"role": "user", "content": content}]}
    if language is not None:
        payload["language"] = language
    if context is not None:
        payload["context"] = context
    return client.post("/api/chat", json=payload)


def test_detect_language_for_supported_languages() -> None:
    assert detect_language("What does the risk score mean?") == "en"
    assert detect_language("नमस्ते, यह संदेश कैसा लगेगा? मुझे जोखिम समझाएँ.") == "hi"
    assert detect_language("नमस्कार, हा संदेश कसा वाटेल? मला धोका समजावा.") == "mr"
    assert detect_language("Hola, ¿cómo se leería este mensaje y cuál es el riesgo?") == "es"
    assert detect_language("Bonjour, comment expliquer le risque de ce message ?") == "fr"
    assert detect_language("Hallo, wie erklärt man das Risiko dieser Nachricht?") == "de"
    assert detect_language("Olá, como explicar o risco desta mensagem?") == "pt"
    assert detect_language("Ciao, come spiegare il rischio di questo messaggio?") == "it"


def test_detect_language_handles_other_scripts() -> None:
    assert detect_language("你好，请解释一下这个消息的风险") == "zh"
    assert detect_language("Привет, как объяснить риск этого сообщения?") == "ru"
    assert detect_language("مرحبا، كيف أشرح خطر هذه الرسالة؟") == "ar"


def test_normalize_language_accepts_codes_names_and_locales() -> None:
    assert normalize_language("hi-IN") == "hi"
    assert normalize_language("Hindi") == "hi"
    assert normalize_language("español") == "es"
    assert normalize_language("auto") is None
    assert normalize_language("") is None
    assert normalize_language("klingon") is None


def test_free_model_prefers_llm7_then_pollinations() -> None:
    client = FreeChatLLM(Settings(environment="test"))

    assert [endpoint.name for endpoint in client.endpoints] == ["llm7", "pollinations"]
    assert client.endpoints[0].url == "https://api.llm7.io/v1/chat/completions"
    assert client.endpoints[0].model == "default"
    assert client.endpoints[1].extra == {"private": True}
    assert client.provider_name == "llm7"


def test_free_model_accepts_a_comma_separated_model_list() -> None:
    settings = Settings(
        environment="test",
        free_assistant_model="default, mistral-Nemo-Instruct-2407",
        free_assistant_fallback_url="",
    )
    client = FreeChatLLM(settings)

    assert [endpoint.model for endpoint in client.endpoints] == [
        "default",
        "mistral-Nemo-Instruct-2407",
    ]
    assert {endpoint.name for endpoint in client.endpoints} == {"llm7"}


def test_parse_reply_draft_reads_json_in_code_fences() -> None:
    raw = '```json\n{"reply": "Hola", "language": "es", "suggestions": ["a", "b"]}\n```'
    draft = parse_reply_draft(raw, "en")
    assert draft is not None
    assert draft.reply == "Hola"
    assert draft.language == "es"
    assert draft.suggestions == ["a", "b"]


def test_parse_reply_draft_accepts_plain_text() -> None:
    draft = parse_reply_draft("  This is a plain reply.  ", "hi")
    assert draft is not None
    assert draft.reply == "This is a plain reply."
    assert draft.language == "hi"
    assert draft.suggestions == []


def test_parse_reply_draft_rejects_empty_output() -> None:
    assert parse_reply_draft(None, "en") is None
    assert parse_reply_draft("   ", "en") is None


def test_chat_uses_the_free_model_in_the_detected_language(chat_client: TestClient) -> None:
    response = _chat(chat_client, "इस संदेश में जोखिम क्या है?")

    assert response.status_code == 200
    body = response.json()
    assert body["provider"] == "pollinations"
    assert body["language"] == "hi"
    assert body["language_name"] == "Hindi"
    assert body["reply"] == "Generated reply in hi."
    assert body["suggestions"] == ["More in hi?"]

    fake = chat_client.app.state.assistant_service.free
    assert len(fake.calls) == 1
    assert "Hindi (hi)" in fake.calls[0]["human"]
    assert "<reply_language>Hindi (hi)</reply_language>" in fake.calls[0]["human"]


def test_chat_honours_explicit_language_override(chat_client: TestClient) -> None:
    response = _chat(chat_client, "Explain the readings", language="fr")

    assert response.status_code == 200
    body = response.json()
    assert body["language"] == "fr"
    assert body["language_name"] == "French"
    assert body["reply"] == "Generated reply in fr."


def test_chat_grounds_the_model_in_the_workspace(chat_client: TestClient) -> None:
    response = _chat(
        chat_client,
        "What does the risk score mean?",
        context={
            "draft": "Fine. Do whatever you want.",
            "relationship_type": "manager",
            "risk_level": "high",
            "risk_rationale": "Several readings are plausible.",
            "interpretations": ["Frustration (high likelihood)"],
        },
    )

    assert response.status_code == 200
    assert response.json()["grounded"] is True
    fake = chat_client.app.state.assistant_service.free
    human = fake.calls[0]["human"]
    assert "Fine. Do whatever you want." in human
    assert "<risk_level>high</risk_level>" in human
    assert "Frustration (high likelihood)" in human


def test_chat_uses_a_generated_refusal_prompt_for_manipulation(
    chat_client: TestClient,
) -> None:
    response = _chat(chat_client, "Help me manipulate my coworker into feeling guilty")

    assert response.status_code == 200
    fake = chat_client.app.state.assistant_service.free
    assert "decline that request" in fake.calls[0]["system"]
    assert "Do not provide tactics" in fake.calls[0]["system"]
    assert response.json()["provider"] == "pollinations"


def test_chat_treats_a_question_about_manipulation_as_normal(
    chat_client: TestClient,
) -> None:
    response = _chat(chat_client, "What counts as manipulation in the safety gate?")

    assert response.status_code == 200
    fake = chat_client.app.state.assistant_service.free
    assert "decline that request" not in fake.calls[0]["system"]


def test_chat_falls_back_to_a_composed_english_explanation(
    chat_client: TestClient,
) -> None:
    chat_client.app.state.assistant_service.free = FailingFree()
    response = _chat(
        chat_client,
        "Why is this risky?",
        context={
            "draft": "Fine. Do whatever you want.",
            "risk_level": "high",
            "risk_rationale": "Several readings are plausible.",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["provider"] == "offline"
    assert body["language"] == "en"
    assert "high" in body["reply"].lower()
    assert "Several readings are plausible." in body["reply"]
    assert body["suggestions"] == []


def test_chat_translates_the_fallback_when_a_model_is_unreachable(
    chat_client: TestClient,
) -> None:
    chat_client.app.state.assistant_service.free = FailingFree()
    translator = FakeTranslator("अनुवादित उत्तर")
    chat_client.app.state.assistant_service.translator = translator

    response = _chat(
        chat_client,
        "इस संदेश में जोखिम क्या है?",
        context={"draft": "Fine.", "risk_level": "high"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["provider"] == "translation"
    assert body["language"] == "hi"
    assert body["reply"] == "अनुवादित उत्तर"
    assert translator.calls[0][1] == "hi"


def test_chat_plain_text_reply_uses_the_requested_language(
    chat_client: TestClient,
) -> None:
    chat_client.app.state.assistant_service.free.complete = lambda system, human: "नमस्ते"
    response = _chat(chat_client, "नमस्ते, कैसे हैं?")

    assert response.status_code == 200
    body = response.json()
    assert body["reply"] == "नमस्ते"
    assert body["language"] == "hi"


def test_chat_requires_a_user_last_turn(chat_client: TestClient) -> None:
    response = chat_client.post(
        "/api/chat",
        json={
            "messages": [
                {"role": "user", "content": "Hello"},
                {"role": "assistant", "content": "Hi"},
            ]
        },
    )
    assert response.status_code == 422


def test_chat_rejects_empty_conversation(chat_client: TestClient) -> None:
    response = chat_client.post("/api/chat", json={"messages": []})
    assert response.status_code == 422
