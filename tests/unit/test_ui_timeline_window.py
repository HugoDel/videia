# SPDX-License-Identifier: GPL-3.0-or-later
"""US3 dans la fenêtre principale : timeline automatique depuis les scènes."""

from pathlib import Path

from pytestqt.qtbot import QtBot

from videia.core.media import VideoInfo
from videia.core.project import TimelineItem
from videia.core.scenes import Scene
from videia.ui.main_window import MainWindow


def _info(path: Path) -> VideoInfo:
    return VideoInfo(path, "h264", 1920, 1080, 25.0, 10.0, True)


def _window(qtbot: QtBot, tmp_path: Path, detected: list[Path]) -> MainWindow:
    def detect(path: Path) -> list[Scene]:
        detected.append(path)
        return [Scene(0, 0.0, 4.0), Scene(1, 4.0, 10.0)]

    w = MainWindow(cache_dir=tmp_path / "cache", probe=_info, detect=detect)
    qtbot.addWidget(w)
    w._ask_proxy = lambda plan: False  # type: ignore[method-assign]
    w.errors = []  # type: ignore[attr-defined]
    w._show_error = w.errors.append  # type: ignore[method-assign,attr-defined]
    return w


def test_auto_timeline_places_one_item_per_scene(qtbot: QtBot, tmp_path: Path) -> None:
    media = tmp_path / "a.mp4"
    media.write_bytes(b"x")
    detected: list[Path] = []
    w = _window(qtbot, tmp_path, detected)
    w.import_panel.add_sources([media])
    with qtbot.waitSignal(w.task_done, timeout=5000) as sig:
        w.build_timeline()
    assert sig.args == ["timeline", ""]
    assert w._timeline == [TimelineItem(0, 0.0, 4.0), TimelineItem(0, 4.0, 10.0)]
    assert len(w.timeline_view.item_rects()) == 2
    assert detected == [media]


def test_auto_timeline_reuses_known_scenes_and_proxy(qtbot: QtBot, tmp_path: Path) -> None:
    a, b = tmp_path / "a.mp4", tmp_path / "b.mp4"
    a.write_bytes(b"x")
    b.write_bytes(b"x")
    detected: list[Path] = []
    w = _window(qtbot, tmp_path, detected)
    w.import_panel.add_sources([a, b])
    w.scenes[a] = [Scene(0, 0.0, 10.0)]
    w.proxies[b] = tmp_path / "b.proxy.mov"
    with qtbot.waitSignal(w.task_done, timeout=5000):
        w.build_timeline()
    assert detected == [tmp_path / "b.proxy.mov"]  # a déjà analysée, b sur son proxy
    assert [t.clip for t in w._timeline] == [0, 1, 1]


def test_auto_timeline_without_videos_reports_error(qtbot: QtBot, tmp_path: Path) -> None:
    w = _window(qtbot, tmp_path, [])
    w.build_timeline()
    assert w.errors == ["Importez d'abord des vidéos."]  # type: ignore[attr-defined]


def test_edits_in_panel_are_kept_in_the_project_and_saved(qtbot: QtBot, tmp_path: Path) -> None:
    from videia.core.project import load_project

    media = tmp_path / "a.mp4"
    media.write_bytes(b"x")
    w = _window(qtbot, tmp_path, [])
    w.import_panel.add_sources([media])
    with qtbot.waitSignal(w.task_done, timeout=5000):
        w.build_timeline()
    w.timeline_view.set_playhead(2.0)
    w.timeline_panel.cut_button.click()  # coupe le plan 0-4 en 0-2 et 2-4
    w.timeline_view.select(2)
    w.timeline_panel.delete_button.click()  # supprime le plan 4-10
    assert w._timeline == [TimelineItem(0, 0.0, 2.0), TimelineItem(0, 2.0, 4.0)]
    target = tmp_path / "p.json"
    w.save_project_to(target)
    assert load_project(target).timeline == w._timeline
