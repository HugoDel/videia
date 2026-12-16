# SPDX-License-Identifier: GPL-3.0-or-later
"""UI branchée sur ffmpeg réel : import -> proxy -> scènes -> projet -> réouverture -> export."""

from pathlib import Path

import pytest
from pytestqt.qtbot import QtBot

from tests.media_factory import make_three_scene_video, requires_ffmpeg
from videia.core.export import DEFAULT_PROFILE, PROFILES
from videia.core.media import probe_video
from videia.ui.main_window import MainWindow

pytestmark = requires_ffmpeg


def test_full_ui_flow(qtbot: QtBot, tmp_path: Path) -> None:
    media = make_three_scene_video(tmp_path / "voyage.mp4", size="1280x720", fps=25, seconds=2)
    w = MainWindow(cache_dir=tmp_path / "cache")
    qtbot.addWidget(w)
    errors: list[str] = []
    w._show_error = errors.append  # type: ignore[method-assign]
    w._ask_proxy = lambda plan: True  # type: ignore[method-assign]

    with qtbot.waitSignal(w.task_done, timeout=120_000) as sig:
        w.import_panel.add_sources([tmp_path])
    assert sig.args == ["proxy", ""]
    proxy = w.proxies[media]
    assert probe_video(proxy).height == 720
    assert w.import_panel.table.item(0, 6).text() == "oui"

    w.import_panel.table.selectRow(0)
    with qtbot.waitSignal(w.task_done, timeout=120_000) as sig:
        w.detect_scenes()
    assert sig.args == ["scenes", ""]
    assert w.scenes_panel.table.rowCount() == 3

    project_file = tmp_path / "p.json"
    w.save_project_to(project_file)
    w2 = MainWindow(cache_dir=tmp_path / "cache")
    qtbot.addWidget(w2)
    w2._show_error = errors.append  # type: ignore[method-assign]
    w2.open_project_from(project_file)
    assert w2.proxies == {media.resolve(): proxy.resolve()}

    w2.import_panel.table.selectRow(0)
    profile = DEFAULT_PROFILE  # AV1 par défaut
    out = tmp_path / "out.mp4"
    with qtbot.waitSignal(w2.task_done, timeout=300_000) as sig:
        w2.export_selected(profile, out)
    assert sig.args == ["export", ""]
    assert probe_video(out).height <= PROFILES[profile].max_height
    assert not errors


def test_drag_and_drop_reorders_real_analysed_timeline_and_export_follows(
    qtbot: QtBot, tmp_path: Path
) -> None:
    """Glisser-déposer sur une vraie analyse de scènes (mire, fractale, vert) puis export."""
    import subprocess

    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    from videia.core.analysis import analyze_videos
    from videia.core.export import NoEncoderError, encoder_works, list_encoders, pick_encoder
    from videia.core.render import render_project
    from videia.ui.timeline_panel import TimelinePanel

    video = make_three_scene_video(tmp_path / "v.mp4", size="320x180", seconds=2)
    project = analyze_videos("v", [probe_video(video)])
    assert len(project.timeline) == 3
    green = project.timeline[2]
    panel = TimelinePanel()
    qtbot.addWidget(panel)
    panel.resize(606, 120)
    panel.set_project(project)
    rects = panel.view.item_rects()
    left, nomod = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    QTest.mousePress(panel.view, left, nomod, QPoint(rects[2].center().x(), 20))
    QTest.mouseMove(panel.view, QPoint(rects[1].center().x(), 20))
    QTest.mouseMove(panel.view, QPoint(0, 20))
    QTest.mouseRelease(panel.view, left, nomod, QPoint(0, 20))
    assert panel.project.timeline[0] == green
    try:
        pick_encoder(PROFILES[DEFAULT_PROFILE].codec, list_encoders(), works=encoder_works)
    except NoEncoderError:
        pytest.skip("aucun encodeur AV1 utilisable")
    out = render_project(panel.project, DEFAULT_PROFILE, tmp_path / "o.mp4")
    first = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(out), "-frames:v", "1", "-vf", "scale=1:1,format=rgb24",
         "-f", "rawvideo", "-"],
        check=True, capture_output=True,
    ).stdout  # fmt: skip
    assert first[1] > first[0] and first[1] > first[2]  # l'export commence par le plan vert
