# SPDX-License-Identifier: GPL-3.0-or-later
"""Export réel : on encode un petit média avec chaque profil dont un encodeur fonctionne."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from videia.core.export import (
    PROFILES,
    NoEncoderError,
    build_command,
    encoder_works,
    list_encoders,
    pick_encoder,
)
from videia.core.media import probe_video

pytestmark = pytest.mark.skipif(
    shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
    reason="ffmpeg/ffprobe absents",
)


@pytest.fixture(scope="module")
def source(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("src") / "src.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=d=2:s=1920x1080:r=25",
         "-f", "lavfi", "-i", "sine=d=2", "-shortest", str(path)],
        check=True,
    )  # fmt: skip
    return path


@pytest.mark.parametrize("key", sorted(PROFILES))
def test_export_profile_produces_expected_file(key: str, source: Path, tmp_path: Path) -> None:
    profile = PROFILES[key]
    try:
        encoder = pick_encoder(profile.codec, list_encoders(), works=encoder_works)
    except NoEncoderError:
        if os.environ.get("VIDEIA_REQUIRE_H264"):
            pytest.fail(f"aucun encodeur {profile.codec} utilisable alors que la CI l'exige")
        pytest.skip(f"aucun encodeur {profile.codec} utilisable sur cette machine")
    out = tmp_path / "out.mp4"
    subprocess.run(build_command(profile, source, out, encoder), check=True, capture_output=True)
    info = probe_video(out)
    assert info.codec == profile.codec
    assert info.height == min(profile.max_height, 1080)
    assert info.has_audio
    assert info.duration == pytest.approx(2.0, abs=0.3)


def test_export_never_upscales(tmp_path: Path) -> None:
    small = tmp_path / "small.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=d=1:s=320x240:r=25", str(small)],
        check=True,
    )
    try:
        encoder = pick_encoder("av1", list_encoders(), works=encoder_works)
    except NoEncoderError:
        pytest.skip("aucun encodeur av1 utilisable")
    out = tmp_path / "out.mp4"
    subprocess.run(
        build_command(PROFILES["archivage-av1"], small, out, encoder),
        check=True,
        capture_output=True,
    )
    assert probe_video(out).height == 240


@pytest.mark.parametrize("key", sorted(PROFILES))
def test_render_timeline_with_every_profile(key: str, tmp_path: Path) -> None:
    from videia.core.project import Clip, Project, TimelineItem
    from videia.core.render import render_project

    profile = PROFILES[key]
    try:
        pick_encoder(profile.codec, list_encoders(), works=encoder_works)
    except NoEncoderError:
        if os.environ.get("VIDEIA_REQUIRE_H264"):
            pytest.fail(f"aucun encodeur {profile.codec} utilisable alors que la CI l'exige")
        pytest.skip(f"aucun encodeur {profile.codec} utilisable sur cette machine")
    src = tmp_path / "s.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=d=4:s=1280x720:r=25",
         "-f", "lavfi", "-i", "sine=d=4", "-shortest", str(src)],
        check=True,
    )  # fmt: skip
    clip = Clip(src, "mpeg4", 1280, 720, 25.0, 4.0, True)
    project = Project("t", [clip], [TimelineItem(0, 0.0, 1.0), TimelineItem(0, 2.0, 3.5)])
    info = probe_video(render_project(project, key, tmp_path / "o.mp4"))
    assert (info.codec, info.has_audio) == (profile.codec, True)
    assert info.height == min(profile.max_height, 720)
    assert info.duration == pytest.approx(2.5, abs=0.3)
