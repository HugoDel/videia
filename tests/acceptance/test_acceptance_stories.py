# SPDX-License-Identifier: GPL-3.0-or-later
"""Critères d'acceptation Given/When/Then de docs/stories/, vérifiés sur de vrais médias."""

import subprocess
from pathlib import Path

import pytest

from tests.media_factory import make_clip, make_three_scene_video, requires_ffmpeg, run_ffmpeg
from videia.core.export import (
    PROFILES,
    NoEncoderError,
    build_command,
    encoder_works,
    list_encoders,
    pick_encoder,
)
from videia.core.media import MediaProbeError, find_videos, probe_video
from videia.core.project import (
    Clip,
    Project,
    ProjectError,
    TimelineItem,
    load_project,
    save_project,
)
from videia.core.proxy import ProxyCache
from videia.core.scenes import detect_scenes

pytestmark = requires_ffmpeg


# ---------- US1 : import ----------
def test_US1_folder_import_keeps_only_videos_recursively_without_duplicates(tmp_path: Path) -> None:
    (tmp_path / "sub").mkdir()
    make_clip(tmp_path / "a.mp4")
    make_clip(tmp_path / "sub" / "b.mov")
    make_clip(tmp_path / "sub" / "c.mkv")
    (tmp_path / "notes.txt").write_text("x")
    (tmp_path / "photo.jpg").write_bytes(b"x")
    found = find_videos([tmp_path, tmp_path / "a.mp4"])
    assert sorted(p.name for p in found) == ["a.mp4", "b.mov", "c.mkv"]


def test_US1_probe_knows_codec_resolution_fps_duration_audio_including_av1(tmp_path: Path) -> None:
    av1 = make_clip(tmp_path / "x.mkv", "testsrc2=d=1:s=320x240:r=25", vcodec="libaom-av1")
    info = probe_video(av1)
    assert info.codec == "av1"
    assert (info.width, info.height) == (320, 240)
    assert info.fps == pytest.approx(25.0)
    assert info.duration == pytest.approx(1.0, abs=0.1)
    assert info.has_audio
    assert not probe_video(make_clip(tmp_path / "m.mp4", audio=False)).has_audio


def test_US1_unreadable_or_non_video_raises_MediaProbeError(tmp_path: Path) -> None:
    fake = tmp_path / "fake.mp4"
    fake.write_text("pas une vidéo")
    with pytest.raises(MediaProbeError):
        probe_video(fake)
    audio_only = tmp_path / "a.mkv"
    run_ffmpeg("-f", "lavfi", "-i", "sine=d=1", str(audio_only))
    with pytest.raises(MediaProbeError):
        probe_video(audio_only)


# ---------- US2 : scènes ----------
def test_US2_three_scenes_detected_contiguous_and_cover_the_video(tmp_path: Path) -> None:
    video = make_three_scene_video(tmp_path / "v.mp4")
    info = probe_video(video)
    scenes = detect_scenes(video)
    assert len(scenes) == 3
    assert scenes[0].start == 0.0
    assert scenes[-1].end == pytest.approx(info.duration)
    assert [s.end for s in scenes[:2]] == [pytest.approx(2.0, abs=0.2), pytest.approx(4.0, abs=0.2)]
    assert all(a.end == b.start for a, b in zip(scenes, scenes[1:], strict=False))


# ---------- US10 : projet ----------
def _project_for(video: Path, proxy: Path | None) -> Project:
    i = probe_video(video)
    clip = Clip(video, i.codec, i.width, i.height, i.fps, i.duration, i.has_audio, proxy)
    return Project("t", [clip], [TimelineItem(0, 0.0, 2.0), TimelineItem(0, 4.0, 6.0)])


def test_US10_roundtrip_identical_and_survives_moving_project_with_media(tmp_path: Path) -> None:
    src = tmp_path / "p1"
    (src / "media").mkdir(parents=True)
    video = make_clip(src / "media" / "a.mp4", "testsrc2=d=7:s=160x120:r=10")
    project = _project_for(video, src / "media" / "a.proxy.mov")
    save_project(project, src / "p.videia.json")
    assert load_project(src / "p.videia.json") == project
    moved = tmp_path / "p2"
    src.rename(moved)
    clip = load_project(moved / "p.videia.json").clips[0]
    assert clip.path == moved / "media" / "a.mp4" and clip.path.is_file()
    assert clip.proxy_path == moved / "media" / "a.proxy.mov"


def test_US10_missing_invalid_or_other_version_raises_ProjectError(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text("{")
    wrong = tmp_path / "v.json"
    wrong.write_text('{"version": 2, "name": "x", "clips": [], "timeline": []}')
    for f in (tmp_path / "absent.json", bad, wrong):
        with pytest.raises(ProjectError):
            load_project(f)


# ---------- US13 : export ----------
def test_US13_profiles_listed_with_bitrates() -> None:
    assert {"whatsapp", "partage-hd", "archivage-hd", "archivage-av1"} <= set(PROFILES)
    assert all(p.video_kbps > 0 and p.audio_kbps > 0 for p in PROFILES.values())


def test_US13_av1_export_real_file_scaled_without_upscale(tmp_path: Path) -> None:
    try:
        enc = pick_encoder("av1", list_encoders(), works=encoder_works)
    except NoEncoderError:
        pytest.skip("aucun encodeur AV1 utilisable")
    big = make_clip(tmp_path / "big.mp4", "testsrc2=d=2:s=1920x1080:r=25")
    out = tmp_path / "out.mp4"

    from tests.media_factory import run_ffmpeg  # noqa: F401

    subprocess.run(
        build_command(PROFILES["archivage-av1"], big, out, enc), check=True, capture_output=True
    )
    info = probe_video(out)
    assert (info.codec, info.height, info.has_audio) == ("av1", 1080, True)


def test_US13_no_encoder_raises() -> None:
    with pytest.raises(NoEncoderError):
        pick_encoder("h264", {"libx264"})  # jamais libx264


# ---------- US14 : proxy ----------
def test_US14_proxy_is_720p_dnxhr_same_duration_linked_and_not_regenerated(tmp_path: Path) -> None:
    src = make_clip(tmp_path / "gopro.mp4", "testsrc2=d=2:s=1920x1080:r=30", vcodec="libx265")
    info = probe_video(src)
    cache = ProxyCache(tmp_path / "cache")
    link = cache.generate(info)
    out = probe_video(link.proxy)
    assert (out.codec, out.height) == ("dnxhd", 720)
    assert abs(out.duration - info.duration) <= 1 / info.fps + 0.05
    assert link.original == src
    stamp = link.proxy.stat().st_mtime_ns
    assert cache.generate(info).proxy.stat().st_mtime_ns == stamp


def test_US14_export_uses_original_not_proxy(tmp_path: Path) -> None:
    src = make_clip(tmp_path / "a.mp4", "testsrc2=d=1:s=320x240:r=25")
    link = ProxyCache(tmp_path / "cache").generate(probe_video(src))
    project = _project_for(src, link.proxy)
    clip = project.clips[0]
    assert clip.edit_path == link.proxy
    cmd = build_command(
        PROFILES["archivage-av1"], clip.export_path, tmp_path / "o.mp4", "libsvtav1"
    )
    assert cmd[cmd.index("-i") + 1] == str(src)


def test_US13_h264_export_uses_free_openh264(tmp_path: Path) -> None:
    import os

    try:
        enc = pick_encoder("h264", list_encoders(), works=encoder_works)
    except NoEncoderError:
        if os.environ.get("VIDEIA_REQUIRE_H264"):
            pytest.fail("H.264 exigé mais aucun encodeur utilisable")
        pytest.skip("aucun encodeur H.264 utilisable")
    if os.environ.get("VIDEIA_REQUIRE_H264"):
        assert enc == "libopenh264"
    big = make_clip(tmp_path / "big.mp4", "testsrc2=d=2:s=1920x1080:r=25")
    out = tmp_path / "wa.mp4"
    subprocess.run(
        build_command(PROFILES["whatsapp"], big, out, enc), check=True, capture_output=True
    )
    info = probe_video(out)
    assert (info.codec, info.height, info.has_audio) == ("h264", 720, True)
