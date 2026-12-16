# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path

import pytest

from videia.core.music import MusicError
from videia.core.music_ai import (
    GeneratedAudio,
    GenerationRequest,
    generate_music,
    not_configured,
    suggest_prompt,
)
from videia.core.project import Clip, Project, TimelineItem


class Fake:
    name = "FauxService"

    def __init__(self, audio: GeneratedAudio | Exception) -> None:
        self.audio = audio
        self.requests: list[GenerationRequest] = []

    def generate(self, request: GenerationRequest, progress=None) -> GeneratedAudio:  # type: ignore[no-untyped-def]
        self.requests.append(request)
        if progress:
            progress(1, 2)
        if isinstance(self.audio, Exception):
            raise self.audio
        return self.audio


def test_request_validation() -> None:
    for prompt in ("", "   ", "x" * 501):
        with pytest.raises(MusicError):
            GenerationRequest(prompt, 30)
    with pytest.raises(MusicError):
        GenerationRequest("calme", 0)


def test_suggest_prompt_uses_places_and_total_duration() -> None:
    clip = Clip(Path("a.mp4"), "h264", 320, 240, 25.0, 100.0, True, place="Annecy")
    clip2 = Clip(Path("b.mp4"), "h264", 320, 240, 25.0, 100.0, True, place="Annecy")
    project = Project("p", [clip, clip2], [TimelineItem(0, 0, 40), TimelineItem(1, 0, 20)])
    request = suggest_prompt(project)
    assert "Annecy" in request.prompt and request.prompt.count("Annecy") == 1
    assert request.duration == 60
    assert suggest_prompt(Project("v")).duration == 10.0  # minimum


def test_generate_writes_cache_and_marks_as_ai(tmp_path: Path) -> None:
    fake = Fake(GeneratedAudio(b"ID3audio", ".mp3", "Matin calme"))
    steps: list[tuple[int, int]] = []
    music = generate_music(
        fake, GenerationRequest("calme", 30), tmp_path / "c", lambda a, b: steps.append((a, b))
    )
    assert music.path.read_bytes() == b"ID3audio" and music.path.parent == tmp_path / "c"
    assert "généré par IA" in music.source and "FauxService" in music.source
    assert "Matin calme" in music.credit() and steps == [(1, 2)]
    assert not list((tmp_path / "c").glob("*.part"))


@pytest.mark.parametrize(
    "audio",
    [
        GeneratedAudio(b""),
        GeneratedAudio(b"x", ".exe"),
        RuntimeError("quota dépassé"),
        MusicError("clé refusée"),
    ],
)
def test_generate_failures_raise_music_error_and_leave_nothing(
    tmp_path: Path, audio: GeneratedAudio | Exception
) -> None:
    with pytest.raises(MusicError):
        generate_music(Fake(audio), GenerationRequest("calme", 30), tmp_path / "c")
    assert not (tmp_path / "c").exists() or list((tmp_path / "c").iterdir()) == []


def test_default_provider_explains_what_is_missing() -> None:
    with pytest.raises(MusicError, match="clé d'API"):
        not_configured("abc")
