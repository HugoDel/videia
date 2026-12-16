# SPDX-License-Identifier: GPL-3.0-or-later
"""Parcours bout en bout : import -> proxy -> scènes -> projet -> rechargement -> export."""

from pathlib import Path

import pytest

from tests.media_factory import make_three_scene_video, requires_ffmpeg
from videia.core.analysis import analyze_videos
from videia.core.export import (
    DEFAULT_PROFILE,
    PROFILES,
    NoEncoderError,
    encoder_works,
    list_encoders,
    pick_encoder,
)
from videia.core.media import find_videos, probe_video
from videia.core.project import Clip, Project, TimelineItem, load_project, save_project
from videia.core.proxy import ProxyCache
from videia.core.render import render_project
from videia.core.scenes import detect_scenes
from videia.core.timeline import delete_item, split_at, total_duration

pytestmark = requires_ffmpeg


def test_import_proxy_scenes_save_reload_export(tmp_path: Path) -> None:
    rushs = tmp_path / "projet" / "rushs"
    rushs.mkdir(parents=True)
    make_three_scene_video(rushs / "voyage.mp4", size="1280x720", fps=25, seconds=2)
    (rushs / "notes.txt").write_text("ignoré")

    # 1. import
    videos = find_videos([rushs.parent])
    assert [v.name for v in videos] == ["voyage.mp4"]
    info = probe_video(videos[0])

    # 2. proxy (cache du projet)
    link = ProxyCache(tmp_path / "projet" / "proxies").generate(info)
    proxy_info = probe_video(link.proxy)
    assert (proxy_info.codec, proxy_info.height) == ("dnxhd", 720)

    # 3. scènes détectées sur le proxy, appliquées à l'original (même durée)
    scenes = detect_scenes(link.proxy)
    assert len(scenes) == 3
    assert scenes[-1].end == pytest.approx(info.duration, abs=0.1)
    # 3. bis (US3) : même résultat par la chaîne d'analyse complète (proxy + scènes + timeline)
    analyzed = analyze_videos(
        "voyage", [info], proxy_cache=ProxyCache(tmp_path / "projet" / "proxies")
    )
    assert len(analyzed.timeline) == 3

    # 4. projet : un plan par scène, sauvegarde puis rechargement après déplacement du dossier
    clip = Clip(
        info.path, info.codec, info.width, info.height, info.fps, info.duration,
        info.has_audio, link.proxy,
    )  # fmt: skip
    project = Project(
        "voyage", [clip], [TimelineItem(0, s.start, min(s.end, info.duration)) for s in scenes]
    )
    # 4. bis (US4) : édition manuelle (coupe puis suppression) avant sauvegarde
    project.timeline = delete_item(split_at(project.timeline, 1.0), 0)
    assert len(project.timeline) == 3
    save_project(project, tmp_path / "projet" / "voyage.videia.json")
    moved = tmp_path / "projet-deplace"
    (tmp_path / "projet").rename(moved)
    loaded = load_project(moved / "voyage.videia.json")
    assert loaded.timeline == project.timeline
    assert loaded.clips[0].path.is_file() and loaded.clips[0].proxy_path.is_file()  # type: ignore[union-attr]

    # 5. export de la timeline éditée depuis les ORIGINAUX, profil AV1 par défaut
    assert loaded.clips[0].edit_path != loaded.clips[0].export_path
    try:
        pick_encoder(PROFILES[DEFAULT_PROFILE].codec, list_encoders(), works=encoder_works)
    except NoEncoderError:
        pytest.skip("aucun encodeur AV1 utilisable")
    out = render_project(loaded, DEFAULT_PROFILE, tmp_path / "export.mp4")
    result = probe_video(out)
    assert (result.codec, result.height, result.has_audio) == ("av1", 720, True)
    assert result.duration == pytest.approx(total_duration(loaded.timeline), abs=0.3)


def test_e2e_with_transition_changes_duration_and_survives_reload(tmp_path: Path) -> None:
    """US6 dans le parcours complet : scènes -> transition -> projet -> rechargement -> export."""
    from videia.core.transitions import Transition, output_duration

    video = make_three_scene_video(tmp_path / "v.mp4", size="640x360", seconds=2)
    info = probe_video(video)
    project = analyze_videos("v", [info])
    assert len(project.timeline) == 3
    project.transition = Transition("fade", 0.5)
    save_project(project, tmp_path / "v.videia.json")
    loaded = load_project(tmp_path / "v.videia.json")
    assert loaded.transition == project.transition
    try:
        pick_encoder(PROFILES[DEFAULT_PROFILE].codec, list_encoders(), works=encoder_works)
    except NoEncoderError:
        pytest.skip("aucun encodeur AV1 utilisable")
    out = render_project(loaded, DEFAULT_PROFILE, tmp_path / "export.mp4")
    result = probe_video(out)
    expected = output_duration(loaded.timeline, loaded.transition)
    assert expected == pytest.approx(total_duration(loaded.timeline) - 1.0, abs=0.1)
    assert result.duration == pytest.approx(expected, abs=0.3) and result.has_audio


def test_e2e_titles_from_real_metadata_through_project_to_export(tmp_path: Path) -> None:
    """US7 : date/GPS lus par ffprobe -> lieu -> projet -> rechargement -> titre dans l'export."""
    import subprocess

    from videia.core.titles import NominatimGeocoder, TitleStyle

    video = make_three_scene_video(tmp_path / "raw.mp4", size="640x360", seconds=2)
    tagged = tmp_path / "v.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(video), "-c", "copy", "-metadata",
         "creation_time=2026-07-14T10:22:11Z", "-metadata", "location=+45.7640+004.8357/",
         str(tagged)],
        check=True,
    )  # fmt: skip
    info = probe_video(tagged)
    assert (info.lat, info.lon) == (pytest.approx(45.764), pytest.approx(4.8357))
    geo = NominatimGeocoder(lambda url: b'{"address": {"city": "Lyon", "country": "France"}}')
    place = geo.reverse(info.lat, info.lon)  # type: ignore[arg-type]
    project = analyze_videos("v", [info])
    project.clips[0].place = place
    project.titles = TitleStyle("bottom-left", two_lines=True, duration=1.0)
    save_project(project, tmp_path / "v.videia.json")
    loaded = load_project(tmp_path / "v.videia.json")
    assert loaded.clips[0].place == "Lyon, France" and loaded.titles == project.titles
    try:
        pick_encoder(PROFILES[DEFAULT_PROFILE].codec, list_encoders(), works=encoder_works)
    except NoEncoderError:
        pytest.skip("aucun encodeur AV1 utilisable")
    out = render_project(loaded, DEFAULT_PROFILE, tmp_path / "export.mp4")
    assert probe_video(out).duration == pytest.approx(6.0, abs=0.3)
    with_title = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", "0.5", "-i", str(out), "-frames:v", "1", "-vf",
         "crop=300:120:0:240,scale=16:8,format=gray", "-f", "rawvideo", "-"],
        check=True, capture_output=True,
    ).stdout  # fmt: skip
    plain = render_project(
        Project(loaded.name, loaded.clips, loaded.timeline), DEFAULT_PROFILE, tmp_path / "p.mp4"
    )
    without = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", "0.5", "-i", str(plain), "-frames:v", "1", "-vf",
         "crop=300:120:0:240,scale=16:8,format=gray", "-f", "rawvideo", "-"],
        check=True, capture_output=True,
    ).stdout  # fmt: skip
    assert with_title != without  # le titre a modifié la zone en bas à gauche


def test_e2e_music_transition_titles_together_through_project(tmp_path: Path) -> None:
    """US6 + US7 + US8 ensemble : scènes -> réglages -> projet -> rechargement -> export unique."""
    import subprocess

    from videia.core.music import AudioMix, local_music
    from videia.core.titles import TitleStyle
    from videia.core.transitions import Transition, output_duration

    video = make_three_scene_video(tmp_path / "v.mp4", size="640x360", seconds=2)
    song = tmp_path / "song.mp3"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=330:d=20", str(song)],
        check=True,
    )
    project = analyze_videos("v", [probe_video(video)])
    project.transition = Transition("fadeblack", 0.4)
    project.titles = TitleStyle("top-center")
    project.clips[0].place = "Lac d'Annecy"
    project.music = local_music(song)
    project.mix = AudioMix(0.8, True)  # US12
    save_project(project, tmp_path / "v.videia.json")
    loaded = load_project(tmp_path / "v.videia.json")
    assert loaded.music == project.music and loaded.transition == project.transition
    assert loaded.mix == AudioMix(0.8, True)
    try:
        pick_encoder(PROFILES[DEFAULT_PROFILE].codec, list_encoders(), works=encoder_works)
    except NoEncoderError:
        pytest.skip("aucun encodeur AV1 utilisable")
    out = render_project(loaded, DEFAULT_PROFILE, tmp_path / "export.mp4")
    result = probe_video(out)
    assert result.duration == pytest.approx(
        output_duration(loaded.timeline, loaded.transition), abs=0.3
    )
    assert result.has_audio


def test_e2e_best_shots_selection_then_export(tmp_path: Path) -> None:
    """US11 dans le parcours : scènes (mire / fractale / vert) -> meilleurs plans -> export."""
    from videia.core.quality import score_items, select_best

    video = make_three_scene_video(tmp_path / "v.mp4", size="320x180", seconds=2)
    project = analyze_videos("v", [probe_video(video)])
    assert len(project.timeline) == 3
    scores = score_items(project)
    project.timeline = select_best(project.timeline, scores, 0.7)  # 2 plans sur 3
    assert len(project.timeline) == 2
    assert project.timeline == sorted(project.timeline, key=lambda t: t.start)  # ordre conservé
    save_project(project, tmp_path / "v.videia.json")
    loaded = load_project(tmp_path / "v.videia.json")
    assert loaded.timeline == project.timeline
    try:
        pick_encoder(PROFILES[DEFAULT_PROFILE].codec, list_encoders(), works=encoder_works)
    except NoEncoderError:
        pytest.skip("aucun encodeur AV1 utilisable")
    out = render_project(loaded, DEFAULT_PROFILE, tmp_path / "export.mp4")
    assert probe_video(out).duration == pytest.approx(total_duration(loaded.timeline), abs=0.3)
