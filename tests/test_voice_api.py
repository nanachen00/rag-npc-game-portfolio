"""Character speech should fail clearly and never call the upstream service in tests."""

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.api import voice
from backend.main import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite+aiosqlite:///{tmp_path / 'voice.db'}")
    with TestClient(app) as test_client:
        yield test_client


def test_speech_requires_configuration(client: TestClient, monkeypatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    response = client.post("/api/voice/speech", json={"npc_id": "andre", "text": "你好"})

    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "VOICE_NOT_CONFIGURED"


def test_speech_uses_character_voice_and_returns_audio(client: TestClient, monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.delenv("OPENAI_TTS_MODEL", raising=False)
    calls = []

    class FakeSpeechClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def post(self, url, *, headers, json):
            calls.append((url, headers, json))
            return httpx.Response(200, content=b"ID3example")

    monkeypatch.setattr(voice.httpx, "AsyncClient", lambda **_kwargs: FakeSpeechClient())

    response = client.post("/api/voice/speech", json={"npc_id": "andre", "text": "你好"})

    assert response.status_code == 200
    assert response.content == b"ID3example"
    assert response.headers["content-type"] == "audio/mpeg"
    assert response.headers["x-character-voice"] == "echo"
    assert response.headers["cache-control"] == "no-store"
    assert calls[0][0] == "https://api.openai.com/v1/audio/speech"
    assert calls[0][2]["model"] == "gpt-4o-mini-tts"
    assert calls[0][2]["voice"] == "echo"
    assert calls[0][2]["input"] == "你好"


def test_upstream_failure_hides_key_and_response(client: TestClient, monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    class FakeSpeechClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def post(self, *_args, **_kwargs):
            return httpx.Response(401, text="upstream private error")

    monkeypatch.setattr(voice.httpx, "AsyncClient", lambda **_kwargs: FakeSpeechClient())

    response = client.post("/api/voice/speech", json={"npc_id": "andre", "text": "你好"})

    assert response.status_code == 502
    assert response.json()["detail"]["code"] == "VOICE_GENERATION_FAILED"
    assert "test-key" not in response.text
    assert "upstream private error" not in response.text
