# SPDX-License-Identifier: GPL-3.0-or-later
import json

import pytest

from videia.core.music import MusicError
from videia.core.music_ai import GenerationRequest
from videia.core.music_elevenlabs import ElevenLabsMusic, make_elevenlabs


class Transport:
    def __init__(self, status: int = 200, body: bytes = b"ID3audio") -> None:
        self.status, self.body, self.calls = status, body, []

    def __call__(self, url: str, headers: dict[str, str], payload: bytes) -> tuple[int, bytes]:
        self.calls.append((url, headers, json.loads(payload)))
        return self.status, self.body


def test_request_is_well_formed() -> None:
    t = Transport()
    audio = ElevenLabsMusic("sk_secret", t).generate(GenerationRequest("calme", 30.0))
    url, headers, body = t.calls[0]
    assert url.startswith("https://api.elevenlabs.io/v1/music")
    assert headers["xi-api-key"] == "sk_secret"
    assert body == {
        "prompt": "calme",
        "music_length_ms": 30000,
        "model_id": "music_v2_5",
        "force_instrumental": True,
    }
    assert audio.data == b"ID3audio" and audio.extension == ".mp3"


@pytest.mark.parametrize(("seconds", "ms"), [(1.0, 3000), (9999.0, 600000)])
def test_duration_is_clamped(seconds: float, ms: int) -> None:
    t = Transport()
    ElevenLabsMusic("k", t).generate(GenerationRequest("x", seconds))
    assert t.calls[0][2]["music_length_ms"] == ms


def test_bad_prompt_shows_suggestion() -> None:
    err = {"detail": {"status": "bad_prompt", "data": {"prompt_suggestion": "musique douce"}}}
    t = Transport(400, json.dumps(err).encode())
    with pytest.raises(MusicError, match="musique douce"):
        ElevenLabsMusic("k", t).generate(GenerationRequest("x", 30))


def test_service_error_message_without_key() -> None:
    err = {"detail": {"status": "quota_exceeded", "message": "quota épuisé"}}
    t = Transport(401, json.dumps(err).encode())
    with pytest.raises(MusicError, match="quota épuisé") as exc:
        ElevenLabsMusic("sk_secret", t).generate(GenerationRequest("x", 30))
    assert "sk_secret" not in str(exc.value)


def test_unparseable_error_and_empty_key() -> None:
    with pytest.raises(MusicError, match="502"):
        ElevenLabsMusic("k", Transport(502, b"<html>")).generate(GenerationRequest("x", 30))
    with pytest.raises(MusicError, match="clé"):
        make_elevenlabs("  ")
    assert make_elevenlabs(" k ").name == "ElevenLabs"
