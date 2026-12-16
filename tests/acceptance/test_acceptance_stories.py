# SPDX-License-Identifier: GPL-3.0-or-later
"""Critères d'acceptation Given/When/Then de docs/stories/, vérifiés sur de vrais médias."""

import json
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
    src = make_clip(tmp_path / "gopro.mp4", "testsrc2=d=2:s=1920x1080:r=30", vcodec="mpeg4")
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


# ---------- US3 : timeline automatique ----------
def _analyzed(tmp_path: Path, with_proxy: bool = False) -> tuple[Path, Project]:
    from videia.core.analysis import analyze_videos

    video = make_three_scene_video(tmp_path / "v.mp4")
    cache = ProxyCache(tmp_path / "cache") if with_proxy else None
    return video, analyze_videos("t", [probe_video(video)], proxy_cache=cache)


def test_US3_each_scene_becomes_a_contiguous_item_covering_the_video(tmp_path: Path) -> None:
    video, project = _analyzed(tmp_path)
    info = probe_video(video)
    tl = project.timeline
    assert len(tl) == 3
    assert tl[0].start == 0.0
    assert all(a.end == b.start for a, b in zip(tl, tl[1:], strict=False))
    assert tl[-1].end == pytest.approx(info.duration, abs=0.05)


def test_US3_scenes_detected_on_proxy_stay_within_the_original_duration(tmp_path: Path) -> None:
    video, project = _analyzed(tmp_path, with_proxy=True)
    clip = project.clips[0]
    assert clip.proxy_path is not None and clip.edit_path == clip.proxy_path
    assert clip.export_path == video
    assert len(project.timeline) == 3
    assert all(t.end <= clip.duration for t in project.timeline)


def test_US3_positions_and_total_duration(tmp_path: Path) -> None:
    from videia.core.timeline import offsets, total_duration

    _, project = _analyzed(tmp_path)
    pos = offsets(project.timeline)
    assert pos[0] == 0.0
    assert pos[1] == pytest.approx(2.0, abs=0.2) and pos[2] == pytest.approx(4.0, abs=0.2)
    assert total_duration(project.timeline) == pytest.approx(6.0, abs=0.1)


def test_US3_two_videos_are_placed_one_after_the_other(tmp_path: Path) -> None:
    from videia.core.analysis import analyze_videos

    a = make_three_scene_video(tmp_path / "a.mp4")
    b = make_clip(tmp_path / "b.mp4", "testsrc2=d=3:s=320x180:r=25")
    project = analyze_videos("t", [probe_video(a), probe_video(b)])
    assert [t.clip for t in project.timeline] == [0, 0, 0, 1]


# ---------- US4 : édition de la timeline ----------
def test_US4_cut_move_delete_on_real_analysis_keep_timeline_consistent(tmp_path: Path) -> None:
    from videia.core.timeline import (
        TimelineError,
        delete_item,
        move_item,
        offsets,
        split_at,
        total_duration,
    )

    _, project = _analyzed(tmp_path)
    tl = project.timeline
    total = total_duration(tl)

    cut = split_at(tl, 1.0)  # dans le plan 0
    assert len(cut) == 4 and cut[0].end == cut[1].start == pytest.approx(1.0, abs=0.01)
    assert total_duration(cut) == pytest.approx(total)
    with pytest.raises(TimelineError):
        split_at(tl, offsets(tl)[1])  # sur une jonction

    moved = move_item(cut, 3, 0)
    assert moved[0] == cut[3] and offsets(moved)[1] == pytest.approx(cut[3].end - cut[3].start)

    removed = delete_item(moved, 0)
    assert total_duration(removed) == pytest.approx(total_duration(moved) - 2.0, abs=0.2)


def test_US4_edited_timeline_survives_save_and_reload(tmp_path: Path) -> None:
    from videia.core.timeline import delete_item, move_item, split_at

    _, project = _analyzed(tmp_path)
    project.timeline = delete_item(move_item(split_at(project.timeline, 1.0), 3, 0), 1)
    save_project(project, tmp_path / "p.videia.json")
    assert load_project(tmp_path / "p.videia.json") == project


# ---------- US5 : export de la timeline ----------
def _av1_or_skip() -> None:
    try:
        pick_encoder("av1", list_encoders(), works=encoder_works)
    except NoEncoderError:
        pytest.skip("aucun encodeur AV1 utilisable")


def test_US5_export_has_items_in_order_right_duration_and_audio(tmp_path: Path) -> None:
    from videia.core.render import render_project
    from videia.core.timeline import move_item, total_duration

    _av1_or_skip()
    _, project = _analyzed(tmp_path)
    project.timeline = move_item(project.timeline, 2, 0)  # le vert (scène 3) en premier
    out = render_project(project, "archivage-av1", tmp_path / "out.mp4")
    info = probe_video(out)
    assert (info.codec, info.has_audio) == ("av1", True)
    assert info.duration == pytest.approx(total_duration(project.timeline), abs=0.3)
    # premier plan = vert uni : la 1re image exportée est verte, pas la mire de la scène 1
    first = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(out), "-frames:v", "1", "-vf", "scale=1:1,format=rgb24",
         "-f", "rawvideo", "-"],
        check=True, capture_output=True,
    ).stdout  # fmt: skip
    assert first[1] > first[0] and first[1] > first[2]  # canal vert dominant


def test_US5_export_reads_originals_not_proxies(tmp_path: Path) -> None:
    from videia.core.render import render_project

    _av1_or_skip()
    _, project = _analyzed(tmp_path, with_proxy=True)
    project.clips[0].proxy_path.unlink()  # type: ignore[union-attr]  # si le proxy était lu : échec
    out = render_project(project, "archivage-av1", tmp_path / "out.mp4")
    assert probe_video(out).duration == pytest.approx(6.0, abs=0.3)


def test_US5_mixed_sizes_and_missing_audio_are_normalised(tmp_path: Path) -> None:
    from videia.core.analysis import analyze_videos
    from videia.core.render import render_project

    _av1_or_skip()
    a = make_clip(tmp_path / "a.mp4", "testsrc2=d=2:s=640x360:r=25")
    b = make_clip(tmp_path / "b.mp4", "testsrc2=d=2:s=320x240:r=30", audio=False)
    project = analyze_videos("t", [probe_video(a), probe_video(b)])
    out = render_project(project, "archivage-av1", tmp_path / "out.mp4")
    info = probe_video(out)
    assert (info.width, info.height, info.has_audio) == (640, 360, True)
    assert info.duration == pytest.approx(4.0, abs=0.3)


def test_US5_partial_cut_exports_only_the_selected_range(tmp_path: Path) -> None:
    from videia.core.render import render_project

    _av1_or_skip()
    video = make_clip(tmp_path / "a.mp4", "testsrc2=d=6:s=320x240:r=25")
    i = probe_video(video)
    clip = Clip(video, i.codec, i.width, i.height, i.fps, i.duration, True)
    project = Project("t", [clip], [TimelineItem(0, 1.0, 2.5)])
    out = render_project(project, "archivage-av1", tmp_path / "out.mp4")
    assert probe_video(out).duration == pytest.approx(1.5, abs=0.25)


def test_US5_empty_timeline_or_ffmpeg_failure_raises_and_leaves_no_file(tmp_path: Path) -> None:
    from videia.core.export import ExportError
    from videia.core.render import render_project

    _av1_or_skip()
    clip = Clip(tmp_path / "absent.mp4", "h264", 320, 240, 25.0, 2.0, True)
    out = tmp_path / "out.mp4"
    with pytest.raises(ExportError):
        render_project(Project("t", [clip], []), "archivage-av1", out)
    with pytest.raises(ExportError):
        render_project(Project("t", [clip], [TimelineItem(0, 0.0, 1.0)]), "archivage-av1", out)
    assert list(tmp_path.glob("out*")) == []


# ---------- US6 : transitions ----------
def _three_clips_project(tmp_path: Path, kind: str, *, audio: bool = True) -> Project:
    from videia.core.transitions import Transition

    clips = []
    for i, src in enumerate(("testsrc2=d=3:s=320x240:r=25", "color=c=green:s=320x240:r=25:d=3")):
        info = probe_video(make_clip(tmp_path / f"c{i}.mp4", src, audio=audio or i == 0))
        clips.append(Clip(info.path, info.codec, info.width, info.height, info.fps,
                          info.duration, info.has_audio))  # fmt: skip
    timeline = [TimelineItem(0, 0.0, 3.0), TimelineItem(1, 0.0, 3.0), TimelineItem(0, 1.0, 3.0)]
    return Project("t", clips, timeline, Transition(kind, 0.5))


@pytest.mark.parametrize("kind", ["fade", "fadeblack", "wipe", "slide"])
def test_US6_each_transition_gives_duration_minus_overlaps_and_audio(
    tmp_path: Path, kind: str
) -> None:
    from videia.core.render import render_project
    from videia.core.transitions import output_duration

    _av1_or_skip()
    project = _three_clips_project(tmp_path, kind)
    out = render_project(project, "archivage-av1", tmp_path / "out.mp4")
    info = probe_video(out)
    expected = output_duration(project.timeline, project.transition)
    assert expected == pytest.approx(7.0)  # 3+3+2 - 2*0.5
    assert info.duration == pytest.approx(expected, abs=0.3)
    assert info.has_audio


def test_US6_none_equals_hard_cut(tmp_path: Path) -> None:
    from videia.core.render import render_project

    _av1_or_skip()
    project = _three_clips_project(tmp_path, "none")
    out = render_project(project, "archivage-av1", tmp_path / "out.mp4")
    assert probe_video(out).duration == pytest.approx(8.0, abs=0.3)


def test_US6_crossfade_really_blends_frames(tmp_path: Path) -> None:
    """Au milieu du fondu entre mire et vert uni, l'image n'est ni la mire ni le vert pur."""
    from videia.core.render import render_project

    _av1_or_skip()
    project = _three_clips_project(tmp_path, "fade")
    project.transition = type(project.transition)("fade", 1.0)
    out = render_project(project, "archivage-av1", tmp_path / "out.mp4")

    def pixel(t: float) -> tuple[int, int, int]:
        raw = subprocess.run(
            ["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(out), "-frames:v", "1", "-vf",
             "crop=40:40:140:100,scale=1:1,format=rgb24", "-f", "rawvideo", "-"],
            check=True, capture_output=True,
        ).stdout  # fmt: skip
        return raw[0], raw[1], raw[2]

    pure_green = pixel(3.5)  # après le fondu 1->2 (2.0 s à 3.0 s)
    assert pure_green[1] > pure_green[0] + 60
    mid = pixel(2.5)
    before = pixel(1.0)
    assert mid != before and mid != pure_green


def test_US6_short_item_is_not_swallowed(tmp_path: Path) -> None:
    from videia.core.render import render_project
    from videia.core.transitions import Transition

    _av1_or_skip()
    project = _three_clips_project(tmp_path, "fade")
    project.timeline = [
        TimelineItem(0, 0.0, 2.0),
        TimelineItem(1, 0.0, 0.6),
        TimelineItem(0, 1.0, 3.0),
    ]
    project.transition = Transition("fade", 1.0)
    out = render_project(project, "archivage-av1", tmp_path / "out.mp4")
    assert probe_video(out).duration == pytest.approx(4.0, abs=0.35)  # 2+0.6+2 - 0.3 - 0.3


def test_US6_mixed_audio_and_sizes_export_succeeds(tmp_path: Path) -> None:
    from videia.core.render import render_project

    _av1_or_skip()
    project = _three_clips_project(tmp_path, "slide", audio=False)  # clip 1 sans audio
    out = render_project(project, "archivage-av1", tmp_path / "out.mp4")
    assert probe_video(out).has_audio


def test_US6_transition_survives_save_and_reload(tmp_path: Path) -> None:
    project = _three_clips_project(tmp_path, "wipe")
    save_project(project, tmp_path / "p.json")
    assert load_project(tmp_path / "p.json").transition == project.transition


# ---------- US7 : titres lieu / date ----------
def _title_project(tmp_path: Path, place: str | None, position: str = "bottom-left", **kw: object):  # type: ignore[no-untyped-def]
    from videia.core.titles import TitleStyle

    video = make_clip(tmp_path / "t.mp4", "color=c=black:s=640x360:r=25:d=6", audio=True)
    info = probe_video(video)
    clip = Clip(info.path, info.codec, info.width, info.height, info.fps, info.duration, True,
                shot_at="2026-07-14T10:22:11Z", place=place)  # fmt: skip
    timeline = [TimelineItem(0, 0.0, 3.0), TimelineItem(0, 3.0, 6.0)]
    style = TitleStyle(position, duration=1.5, **kw)  # type: ignore[arg-type]
    return Project("t", [clip], timeline, titles=style)


def _luma_region(video: Path, t: float, box: str) -> float:
    """Luminance maximale (0-255, après réduction 16x6) d'une zone `w:h:x:y` à l'instant t."""
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(video), "-frames:v", "1", "-vf",
         f"crop={box},scale=16:6,format=gray", "-f", "rawvideo", "-"],
        check=True, capture_output=True,
    ).stdout  # fmt: skip
    return float(max(raw))


def test_US7_metadata_date_and_gps_are_read_at_probe(tmp_path: Path) -> None:
    video = tmp_path / "m.mp4"
    run_ffmpeg("-f", "lavfi", "-i", "testsrc2=d=1:s=320x240:r=25", "-metadata",
               "creation_time=2026-07-14T10:22:11Z", "-metadata", "location=+45.7640+004.8357/",
               "-pix_fmt", "yuv420p", str(video))  # fmt: skip
    info = probe_video(video)
    assert info.shot_at is not None and info.shot_at.startswith("2026-07-14")
    assert (info.lat, info.lon) == (pytest.approx(45.764), pytest.approx(4.8357))
    assert probe_video(make_clip(tmp_path / "n.mp4")).lat is None


def test_US7_title_appears_at_sequence_start_then_disappears_only_on_first_item(
    tmp_path: Path,
) -> None:
    from videia.core.render import render_project

    _av1_or_skip()
    project = _title_project(tmp_path, "Lyon, France")
    out = render_project(project, "archivage-av1", tmp_path / "o.mp4")
    zone = "300:80:0:280"  # bas gauche
    assert _luma_region(out, 0.8, zone) > 30  # titre affiché (fond noir -> texte blanc)
    assert _luma_region(out, 2.5, zone) < 5  # disparu après 1,5 s
    assert _luma_region(out, 3.8, zone) < 5  # 2e plan du même clip : pas de nouveau titre


@pytest.mark.parametrize(
    ("position", "zone", "opposite"),
    [
        ("bottom-left", "250:90:0:270", "250:90:390:0"),
        ("bottom-right", "250:90:390:270", "250:90:0:0"),
        ("top-left", "250:90:0:0", "250:90:390:270"),
        ("bottom-center", "200:90:220:270", "200:90:0:0"),
    ],
)
def test_US7_placement(tmp_path: Path, position: str, zone: str, opposite: str) -> None:
    from videia.core.render import render_project

    _av1_or_skip()
    out = render_project(
        _title_project(tmp_path, "Lyon", position), "archivage-av1", tmp_path / "o.mp4"
    )
    assert _luma_region(out, 0.8, zone) > 30
    assert _luma_region(out, 0.8, opposite) < 5


def test_US7_two_lines_use_two_rows(tmp_path: Path) -> None:
    from videia.core.render import render_project

    _av1_or_skip()
    project = _title_project(tmp_path, "Lyon", two_lines=True)
    out = render_project(project, "archivage-av1", tmp_path / "o.mp4")
    assert _luma_region(out, 0.8, "250:24:0:288") > 30  # ligne du haut
    assert _luma_region(out, 0.8, "250:24:0:312") > 30  # ligne du bas


def test_US7_special_characters_in_place_do_not_break_export(tmp_path: Path) -> None:
    from videia.core.render import render_project

    _av1_or_skip()
    project = _title_project(tmp_path, "Côte d'Azur : 100% soleil \\o/")
    out = render_project(project, "archivage-av1", tmp_path / "o.mp4")
    assert _luma_region(out, 0.8, "400:90:0:270") > 30


def test_US7_no_place_no_date_means_no_title(tmp_path: Path) -> None:
    from videia.core.render import render_project

    _av1_or_skip()
    project = _title_project(tmp_path, None)
    project.clips[0].shot_at = None
    out = render_project(project, "archivage-av1", tmp_path / "o.mp4")
    assert _luma_region(out, 0.8, "300:80:0:280") < 5


def test_US7_titles_disabled_by_default(tmp_path: Path) -> None:
    from videia.core.render import render_project

    _av1_or_skip()
    project = _title_project(tmp_path, "Lyon")
    project.titles = None
    out = render_project(project, "archivage-av1", tmp_path / "o.mp4")
    assert _luma_region(out, 0.8, "300:80:0:280") < 5


def test_US7_titles_with_transitions_and_two_sources(tmp_path: Path) -> None:
    from videia.core.render import render_project
    from videia.core.transitions import Transition

    _av1_or_skip()
    project = _three_clips_project(tmp_path, "fade")
    for clip in project.clips:
        clip.place, clip.shot_at = "Annecy", "2026-08-01T09:00:00Z"
    from videia.core.titles import TitleStyle

    project.titles = TitleStyle("bottom-center")
    project.transition = Transition("fade", 0.5)
    out = render_project(project, "archivage-av1", tmp_path / "o.mp4")
    assert probe_video(out).duration == pytest.approx(7.0, abs=0.3)


def test_US7_metadata_and_titles_survive_save_and_reload(tmp_path: Path) -> None:
    project = _title_project(tmp_path, "Lyon, France")
    project.clips[0].lat, project.clips[0].lon = 45.76, 4.84
    save_project(project, tmp_path / "p.json")
    loaded = load_project(tmp_path / "p.json")
    assert loaded.titles == project.titles
    assert (loaded.clips[0].place, loaded.clips[0].lat, loaded.clips[0].shot_at) == (
        "Lyon, France",
        45.76,
        "2026-07-14T10:22:11Z",
    )


# ---------- US8 : musique de fond ----------
def _music_file(tmp_path: Path, seconds: float, name: str = "song.mp3") -> Path:
    path = tmp_path / name
    run_ffmpeg("-f", "lavfi", "-i", f"sine=f=440:d={seconds}", "-b:a", "128k", str(path))
    return path


def _silent_project(tmp_path: Path, seconds: float = 4.0) -> Project:
    video = make_clip(tmp_path / "s.mp4", f"testsrc2=d={seconds}:s=320x240:r=25", audio=False)
    info = probe_video(video)
    clip = Clip(info.path, info.codec, info.width, info.height, info.fps, info.duration, False)
    return Project("t", [clip], [TimelineItem(0, 0.0, seconds)])


def _max_volume_db(video: Path, start: float, length: float) -> float:
    """Volume maximal (dB) de la piste audio sur [start, start+length]."""
    res = subprocess.run(
        ["ffmpeg", "-hide_banner", "-ss", str(start), "-t", str(length), "-i", str(video),
         "-vn", "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    )  # fmt: skip
    for line in res.stderr.splitlines():
        if "max_volume" in line:
            return float(line.split("max_volume:")[1].split("dB")[0])
    return -91.0


def test_US8_music_on_silent_video_fills_the_audio_track(tmp_path: Path) -> None:
    from videia.core.music import local_music
    from videia.core.render import render_project

    _av1_or_skip()
    project = _silent_project(tmp_path)
    project.music = local_music(_music_file(tmp_path, 10))
    out = render_project(project, "archivage-av1", tmp_path / "o.mp4")
    info = probe_video(out)
    assert info.has_audio
    assert info.duration == pytest.approx(4.0, abs=0.3)  # musique plus longue : durée de la vidéo
    assert _max_volume_db(out, 1.0, 1.0) > -40  # la musique est audible


def test_US8_without_music_the_silent_video_stays_silent(tmp_path: Path) -> None:
    from videia.core.render import render_project

    _av1_or_skip()
    out = render_project(_silent_project(tmp_path), "archivage-av1", tmp_path / "o.mp4")
    assert _max_volume_db(out, 1.0, 1.0) < -60


def test_US8_short_music_loops_until_the_end_and_fades_out(tmp_path: Path) -> None:
    from videia.core.music import local_music
    from videia.core.render import render_project

    _av1_or_skip()
    project = _silent_project(tmp_path, 6.0)
    project.music = local_music(_music_file(tmp_path, 1.5))  # 4 fois plus courte
    out = render_project(project, "archivage-av1", tmp_path / "o.mp4")
    assert probe_video(out).duration == pytest.approx(6.0, abs=0.3)
    assert _max_volume_db(out, 4.0, 0.5) > -40  # encore de la musique (bouclée) à 4 s
    assert _max_volume_db(out, 5.85, 0.15) < _max_volume_db(out, 3.0, 0.5) - 6  # fondu de sortie


def test_US8_volume_setting_scales_the_music_and_zero_is_silence(tmp_path: Path) -> None:
    from videia.core.music import local_music
    from videia.core.render import render_project

    _av1_or_skip()
    levels = {}
    for volume in (0.0, 0.2, 1.0):
        project = _silent_project(tmp_path)
        project.music = local_music(_music_file(tmp_path, 10))
        project.music.volume = volume
        out = render_project(project, "archivage-av1", tmp_path / f"o{volume}.mp4")
        levels[volume] = _max_volume_db(out, 1.0, 1.0)
    assert levels[0.0] < -60
    assert levels[1.0] - levels[0.2] == pytest.approx(14.0, abs=3.0)  # 20*log10(5) ~ 14 dB


def test_US8_music_over_video_with_audio_and_transitions(tmp_path: Path) -> None:
    from videia.core.music import local_music
    from videia.core.render import render_project

    _av1_or_skip()
    project = _three_clips_project(tmp_path, "fade")
    project.music = local_music(_music_file(tmp_path, 20))
    out = render_project(project, "archivage-av1", tmp_path / "o.mp4")
    assert probe_video(out).duration == pytest.approx(7.0, abs=0.3)  # transitions déduites
    assert probe_video(out).has_audio


def test_US8_downloaded_track_is_attached_with_credit_and_exported(tmp_path: Path) -> None:
    from videia.core.music import JamendoProvider, download_track
    from videia.core.render import render_project

    _av1_or_skip()
    mp3 = _music_file(tmp_path, 3).read_bytes()  # « téléchargement » simulé d'un vrai mp3
    payload = json.dumps(
        {"headers": {"status": "success"},
         "results": [{"id": "7", "name": "Matin", "artist_name": "Zoé", "duration": 3,
                      "audiodownload": "https://x/7.mp3", "license_ccurl": "https://cc/by"}]}
    ).encode()  # fmt: skip
    track = JamendoProvider("cid", lambda u: payload).search("matin")[0]
    project = _silent_project(tmp_path)
    project.music = download_track(track, tmp_path / "cache", lambda u: mp3)
    assert "Zoé" in project.music.credit() and "Matin" in project.music.credit()
    out = render_project(project, "archivage-av1", tmp_path / "o.mp4")
    assert _max_volume_db(out, 1.0, 1.0) > -40
    save_project(project, tmp_path / "p.json")
    assert load_project(tmp_path / "p.json").music == project.music


def test_US8_invalid_audio_file_fails_cleanly_without_partial_output(tmp_path: Path) -> None:
    from videia.core.export import ExportError
    from videia.core.music import Music
    from videia.core.render import render_project

    _av1_or_skip()
    project = _silent_project(tmp_path)
    broken = tmp_path / "x.mp3"
    broken.write_bytes(b"pas de l'audio")
    project.music = Music(broken)
    with pytest.raises(ExportError):
        render_project(project, "archivage-av1", tmp_path / "o.mp4")
    assert list(tmp_path.glob("o*")) == []


# ---------- US12 : mixage ----------
def _band_db(video: Path, freq: int, start: float = 1.0, length: float = 1.5) -> float:
    """Niveau maximal (dB) autour d'une fréquence : sépare la musique du son des vidéos."""
    res = subprocess.run(
        ["ffmpeg", "-hide_banner", "-ss", str(start), "-t", str(length), "-i", str(video), "-vn",
         "-af", f"bandpass=f={freq}:width_type=h:w=60,volumedetect", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    )  # fmt: skip
    for line in res.stderr.splitlines():
        if "max_volume" in line:
            return float(line.split("max_volume:")[1].split("dB")[0])
    return -91.0


def _loud_project(tmp_path: Path, *, noisy_seconds: float | None = None) -> Project:
    """6 s de vidéo avec un son à 1000 Hz (toute la durée, ou seulement les premières secondes)."""
    video = tmp_path / "loud.mp4"
    audio = "sine=f=1000:d=6"
    if noisy_seconds is not None:
        audio = f"aevalsrc='if(lt(t,{noisy_seconds}),0.5*sin(2*PI*1000*t),0)':d=6:s=48000"
    run_ffmpeg("-f", "lavfi", "-i", "testsrc2=d=6:s=320x240:r=25", "-f", "lavfi", "-i", audio,
               "-pix_fmt", "yuv420p", "-shortest", str(video))  # fmt: skip
    info = probe_video(video)
    clip = Clip(info.path, info.codec, info.width, info.height, info.fps, info.duration, True)
    return Project("t", [clip], [TimelineItem(0, 0.0, 6.0)])


def _with_music(project: Project, tmp_path: Path, volume: float = 1.0) -> Project:
    from videia.core.music import Music

    project.music = Music(_music_file(tmp_path, 10), volume)
    return project


def test_US12_video_volume_zero_leaves_only_the_music(tmp_path: Path) -> None:
    from videia.core.music import AudioMix
    from videia.core.render import render_project

    _av1_or_skip()
    project = _with_music(_loud_project(tmp_path), tmp_path)
    project.mix = AudioMix(0.0)
    out = render_project(project, "archivage-av1", tmp_path / "o.mp4")
    assert _band_db(out, 1000) < -40  # plus de son de vidéo (fuite du filtre en bande tolérée)
    assert _band_db(out, 440) > -40  # musique présente


def test_US12_video_volume_halved_is_about_6db_lower_with_and_without_music(
    tmp_path: Path,
) -> None:
    from videia.core.music import AudioMix
    from videia.core.render import render_project

    _av1_or_skip()
    levels = {}
    for with_music in (False, True):
        for vol in (1.0, 0.5):
            project = _loud_project(tmp_path)
            if with_music:
                _with_music(project, tmp_path, 0.3)
            project.mix = AudioMix(vol)
            out = render_project(project, "archivage-av1", tmp_path / f"o{with_music}{vol}.mp4")
            levels[with_music, vol] = _band_db(out, 1000)
    for with_music in (False, True):
        assert levels[with_music, 1.0] - levels[with_music, 0.5] == pytest.approx(6.0, abs=2.0)


def test_US12_ducking_lowers_the_music_while_videos_make_noise_and_restores_it(
    tmp_path: Path,
) -> None:
    from videia.core.music import AudioMix
    from videia.core.render import render_project

    _av1_or_skip()
    result = {}
    for ducking in (False, True):
        project = _with_music(_loud_project(tmp_path, noisy_seconds=3), tmp_path, 1.0)
        project.mix = AudioMix(1.0, ducking)
        out = render_project(project, "archivage-av1", tmp_path / f"d{ducking}.mp4")
        result[ducking] = (_band_db(out, 440, 1.0, 1.5), _band_db(out, 440, 4.2, 1.0))
    noisy_off, quiet_off = result[False]
    noisy_on, quiet_on = result[True]
    assert noisy_off - noisy_on >= 6  # musique baissée d'au moins 6 dB pendant le bruit
    assert quiet_on > quiet_off - 3  # revenue à son volume dans le silence


def test_US12_ducking_with_silent_video_keeps_the_music_level(tmp_path: Path) -> None:
    from videia.core.music import AudioMix, local_music
    from videia.core.render import render_project

    _av1_or_skip()
    levels = []
    for ducking in (False, True):
        project = _silent_project(tmp_path)
        project.music = local_music(_music_file(tmp_path, 10))
        project.mix = AudioMix(1.0, ducking)
        out = render_project(project, "archivage-av1", tmp_path / f"s{ducking}.mp4")
        levels.append(_band_db(out, 440))
    assert levels[1] == pytest.approx(levels[0], abs=1.5)


def test_US12_video_volume_without_music_and_invalid_values(tmp_path: Path) -> None:
    from videia.core.music import AudioMix, MusicError
    from videia.core.render import render_project

    _av1_or_skip()
    project = _loud_project(tmp_path)
    project.mix = AudioMix(0.0)
    out = render_project(project, "archivage-av1", tmp_path / "o.mp4")
    assert _band_db(out, 1000) < -50
    with pytest.raises(MusicError):
        AudioMix(2.5)


def test_US12_mix_survives_save_and_reload(tmp_path: Path) -> None:
    from videia.core.music import AudioMix

    project = _loud_project(tmp_path)
    project.mix = AudioMix(0.3, True)
    save_project(project, tmp_path / "p.json")
    assert load_project(tmp_path / "p.json").mix == AudioMix(0.3, True)


# ---------- Progression d'export (manque signalé par Hugo) ----------
def test_export_progress_is_reported_increasing_and_ends_at_full(tmp_path: Path) -> None:
    from videia.core.render import PROGRESS_STEPS, render_project

    _av1_or_skip()
    project = _three_clips_project(tmp_path, "fade")
    seen: list[tuple[int, int]] = []
    out = render_project(
        project, "archivage-av1", tmp_path / "o.mp4", progress=lambda c, t: seen.append((c, t))
    )
    assert probe_video(out).duration == pytest.approx(7.0, abs=0.3)  # même résultat qu'avec
    values = [c for c, _ in seen]
    assert values[0] == 0 and values[-1] == PROGRESS_STEPS
    assert values == sorted(values) and len(set(values)) > 2  # plusieurs paliers, jamais en recul
    assert all(t == PROGRESS_STEPS for _, t in seen)


def test_export_progress_failure_still_raises_and_leaves_no_file(tmp_path: Path) -> None:
    from videia.core.export import ExportError
    from videia.core.render import render_project

    _av1_or_skip()
    clip = Clip(tmp_path / "absent.mp4", "h264", 320, 240, 25.0, 2.0, True)
    out = tmp_path / "out.mp4"
    with pytest.raises(ExportError, match="ffmpeg a échoué"):
        render_project(
            Project("t", [clip], [TimelineItem(0, 0.0, 1.0)]),
            "archivage-av1",
            out,
            progress=lambda c, t: None,
        )
    assert list(tmp_path.glob("out*")) == []


# ---------- US11 : meilleurs plans ----------
def _quality_project(tmp_path: Path, *, with_proxy: bool = False) -> Project:
    sources = (
        "testsrc2=d=2:s=320x240:r=25",  # net et en mouvement
        "testsrc2=d=2:s=320x240:r=25,gblur=sigma=15",  # flou
        "color=c=gray:s=320x240:r=25:d=2",  # figé et plat
    )
    clips = []
    for i, src in enumerate(sources):
        info = probe_video(make_clip(tmp_path / f"q{i}.mp4", src, vcodec="mpeg4"))
        proxy = ProxyCache(tmp_path / "px").generate(info).proxy if with_proxy else None
        clips.append(Clip(info.path, info.codec, info.width, info.height, info.fps,
                          info.duration, True, proxy))  # fmt: skip
    return Project("q", clips, [TimelineItem(i, 0.0, 2.0) for i in range(3)])


def test_US11_sharp_moving_plan_scores_above_blurry_and_static_ones(tmp_path: Path) -> None:
    from videia.core.quality import score_items

    scores = score_items(_quality_project(tmp_path))
    sharp, blurry, flat = (s.score for s in scores)
    assert sharp == pytest.approx(1.0, abs=0.01)
    assert sharp > blurry and sharp > flat
    assert scores[0].sharpness > 3 * scores[1].sharpness  # le flou est mesuré
    assert scores[2].motion == 0 and scores[0].motion > 1  # le plan figé n'a aucun mouvement


def test_US11_keep_ratio_budget_order_and_never_empty(tmp_path: Path) -> None:
    from videia.core.quality import score_items, select_best
    from videia.core.timeline import total_duration

    project = _quality_project(tmp_path)
    scores = score_items(project)
    best_idx = max(range(3), key=lambda i: scores[i].score)
    assert best_idx == 0
    half = select_best(project.timeline, scores, 0.5)  # 3 s sur 6 : un seul plan de 2 s
    assert half == [project.timeline[0]] and total_duration(half) <= 3.0
    two = select_best(project.timeline, scores, 0.7)  # 4,2 s : deux plans
    assert len(two) == 2 and two[0] == project.timeline[0]  # ordre d'origine
    assert select_best(project.timeline, scores, 0.05) == [project.timeline[0]]  # jamais vide
    assert select_best(project.timeline, scores, 1.0) == project.timeline


def test_US11_analysis_runs_on_the_proxy_and_export_still_uses_originals(tmp_path: Path) -> None:
    from videia.core.quality import score_items, select_best
    from videia.core.render import render_project

    _av1_or_skip()
    project = _quality_project(tmp_path, with_proxy=True)
    seen: list[str] = []
    from videia.core.quality import sample_frames

    def spy(path: str, start: float, end: float) -> list[bytes]:
        seen.append(path)
        return sample_frames(path, start, end)

    scores = score_items(project, spy)
    assert seen and all(p.endswith(".mov") for p in seen)  # proxy DNxHR analysé
    project.timeline = select_best(project.timeline, scores, 0.7)
    for clip in project.clips:
        assert clip.proxy_path is not None
        clip.proxy_path.unlink()  # si l'export lisait le proxy, il échouerait
    out = render_project(project, "archivage-av1", tmp_path / "o.mp4")
    assert probe_video(out).duration == pytest.approx(4.0, abs=0.3)


def test_US11_unreadable_file_and_bad_ratio_raise_without_changes(tmp_path: Path) -> None:
    from videia.core.quality import QualityError, score_items, select_best

    broken = Clip(tmp_path / "absent.mp4", "h264", 320, 240, 25.0, 2.0, True)
    project = Project("t", [broken], [TimelineItem(0, 0.0, 1.0)])
    with pytest.raises(QualityError):
        score_items(project)
    with pytest.raises(QualityError):
        select_best(project.timeline, [], 0.5)


# ---------- US9 : musique générée par IA (faux service, audio réel) ----------
def test_US9_generated_music_is_attached_exported_and_saved(tmp_path: Path) -> None:
    from videia.core.music_ai import GeneratedAudio, GenerationRequest, generate_music
    from videia.core.render import render_project

    _av1_or_skip()
    audio = _music_file(tmp_path, 3).read_bytes()  # vrai MP3 renvoyé par le « service »

    class Service:
        name = "Faux"

        def generate(self, request: GenerationRequest, progress: object = None) -> GeneratedAudio:
            assert request.duration == 4.0 and "calme" in request.prompt
            return GeneratedAudio(audio, ".mp3", "Matin IA")

    project = _silent_project(tmp_path)
    project.music = generate_music(
        Service(), GenerationRequest("musique calme", 4.0), tmp_path / "ia"
    )
    assert "généré par IA" in project.music.source
    out = render_project(project, "archivage-av1", tmp_path / "o.mp4")
    assert _max_volume_db(out, 1.0, 1.0) > -40  # la musique générée est audible
    save_project(project, tmp_path / "p.json")
    assert load_project(tmp_path / "p.json").music == project.music


def test_US9_service_failures_leave_project_and_disk_untouched(tmp_path: Path) -> None:
    from videia.core.music import MusicError
    from videia.core.music_ai import GeneratedAudio, GenerationRequest, generate_music

    class Down:
        name = "Faux"

        def generate(self, request: GenerationRequest, progress: object = None) -> GeneratedAudio:
            raise OSError("service indisponible")

    project = _silent_project(tmp_path)
    with pytest.raises(MusicError, match="service indisponible"):
        generate_music(Down(), GenerationRequest("calme", 4.0), tmp_path / "ia")
    assert project.music is None and not (tmp_path / "ia").exists()
