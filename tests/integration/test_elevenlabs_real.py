# SPDX-License-Identifier: GPL-3.0-or-later
"""Appel réel ElevenLabs (consomme des crédits) : seulement si ELEVENLABS_API_KEY est définie."""

import os

import pytest

from videia.core.music import MusicError
from videia.core.music_ai import GenerationRequest
from videia.core.music_elevenlabs import make_elevenlabs

pytestmark = pytest.mark.skipif(
    not os.environ.get("ELEVENLABS_API_KEY"), reason="ELEVENLABS_API_KEY absente"
)


def test_real_generation_returns_audio() -> None:
    try:
        audio = make_elevenlabs(os.environ["ELEVENLABS_API_KEY"]).generate(
            GenerationRequest("musique douce au piano", 3.0)
        )
    except MusicError as exc:
        if "free" in str(exc):
            pytest.skip(f"plan sans accès API Music : {exc}")
        raise
    assert len(audio.data) > 1000 and audio.extension == ".mp3"
