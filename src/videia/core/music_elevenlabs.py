# SPDX-License-Identifier: GPL-3.0-or-later
"""Fournisseur de musique IA ElevenLabs (US15) : `POST https://api.elevenlabs.io/v1/music`.

Sans dépendance (urllib). La clé n'est jamais journalisée ni incluse dans les messages d'erreur.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable

from videia.core.music import MusicError
from videia.core.music_ai import GeneratedAudio, GenerationRequest

API_URL = "https://api.elevenlabs.io/v1/music?output_format=mp3_44100_128"
MODEL_ID = "music_v2_5"
MIN_MS = 3_000
MAX_MS = 600_000

Transport = Callable[[str, dict[str, str], bytes], tuple[int, bytes]]


def _post(url: str, headers: dict[str, str], payload: bytes) -> tuple[int, bytes]:
    if not url.startswith("https://"):
        raise MusicError("seules les adresses https sont acceptées")
    req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:  # noqa: S310 - https vérifié
            return int(resp.status), bytes(resp.read())
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def _error_message(status: int, body: bytes) -> str:
    try:
        detail = json.loads(body).get("detail")
    except (ValueError, AttributeError):
        return f"le service a répondu {status}"
    if isinstance(detail, dict):
        data = detail.get("data")
        if isinstance(data, dict) and data.get("prompt_suggestion"):
            return f"description refusée ; suggestion : {data['prompt_suggestion']}"
        if detail.get("message"):
            return str(detail["message"])
    if isinstance(detail, str):
        return detail
    return f"le service a répondu {status}"


class ElevenLabsMusic:
    name = "ElevenLabs"

    def __init__(self, api_key: str, transport: Transport = _post) -> None:
        self._key = api_key
        self._transport = transport

    def generate(
        self, request: GenerationRequest, progress: Callable[[int, int], None] | None = None
    ) -> GeneratedAudio:
        ms = min(max(round(request.duration * 1000), MIN_MS), MAX_MS)
        body = {
            "prompt": request.prompt,
            "music_length_ms": ms,
            "model_id": MODEL_ID,
            "force_instrumental": request.instrumental,
        }
        headers = {
            "xi-api-key": self._key,
            "Content-Type": "application/json",
            "User-Agent": "videia/0.1",
        }
        status, data = self._transport(API_URL, headers, json.dumps(body).encode())
        if status != 200:
            raise MusicError(f"ElevenLabs : {_error_message(status, data)}")
        return GeneratedAudio(data, ".mp3", "Musique générée par IA (ElevenLabs)")


def make_elevenlabs(api_key: str) -> ElevenLabsMusic:
    key = api_key.strip()
    if not key:
        raise MusicError("saisissez votre clé d'API ElevenLabs")
    return ElevenLabsMusic(key)
