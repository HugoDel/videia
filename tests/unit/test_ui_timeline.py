# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt
from pytestqt.qtbot import QtBot

from videia.core.media import VideoInfo
from videia.core.project import Clip, Project, TimelineItem
from videia.ui.main_window import MainWindow
from videia.ui.timeline_view import TimelineView


def _project() -> Project:
    clip = Clip(Path("a.mp4"), "h264", 1920, 1080, 25.0, 10.0, True)
    tl = [TimelineItem(0, 0.0, 2.0), TimelineItem(0, 2.0, 6.0), TimelineItem(0, 6.0, 10.0)]
    return Project("p", [clip], tl)


def _view(qtbot: QtBot) -> TimelineView:
    view = TimelineView()
    qtbot.addWidget(view)
    view.resize(606, 80)  # 600 px utiles pour 10 s -> 60 px/s
    view.set_project(_project())
    return view


def test_blocks_are_proportional_and_contiguous(qtbot: QtBot) -> None:
    view = _view(qtbot)
    rects = view.item_rects()
    per_second = (view.width() - 12) / 10.0
    assert [r.width() for r in rects] == [round(s * per_second) - 1 for s in (2, 4, 4)]
    assert rects[1].left() == rects[0].right() + 2  # 1 px d'écart visuel
    assert rects[2].right() + 1 <= view.width() - 6 + 1


def test_click_selects_item_and_moves_playhead(qtbot: QtBot) -> None:
    view = _view(qtbot)
    with qtbot.waitSignal(view.selection_changed) as sig:
        qtbot.mouseClick(
            view, Qt.MouseButton.LeftButton, pos=QPoint(6 + round(3 * (view.width() - 12) / 10), 20)
        )  # t = 3 s
    assert sig.args == [1]
    assert view.selected == 1
    assert view.playhead == pytest.approx(3.0, abs=0.05)


def test_click_outside_items_clears_selection(qtbot: QtBot) -> None:
    view = _view(qtbot)
    view.select(0)
    qtbot.mouseClick(view, Qt.MouseButton.LeftButton, pos=QPoint(2, 20))
    assert view.selected == -1


def test_empty_timeline_does_not_crash(qtbot: QtBot) -> None:
    view = TimelineView()
    qtbot.addWidget(view)
    view.resize(300, 80)
    view.grab()
    qtbot.mouseClick(view, Qt.MouseButton.LeftButton, pos=QPoint(50, 20))
    assert view.selected == -1


def test_view_renders_without_error(qtbot: QtBot) -> None:
    assert not _view(qtbot).grab().isNull()


def _info(name: str) -> VideoInfo:
    return VideoInfo(Path(name), "h264", 1920, 1080, 25.0, 10.0, True)


def test_main_window_analysis_fills_timeline(qtbot: QtBot, tmp_path: Path) -> None:
    calls: list[tuple[int, bool]] = []

    def fake_analyze(videos: list[VideoInfo], with_proxy: bool) -> Project:
        calls.append((len(videos), with_proxy))
        return _project()

    (tmp_path / "a.mp4").touch()
    win = MainWindow(analyze=fake_analyze, probe=lambda p: _info(p.name))
    qtbot.addWidget(win)
    assert not win.analyze_button.isEnabled()
    win.import_panel.add_sources([tmp_path])
    assert win.analyze_button.isEnabled()
    win.start_analysis()
    qtbot.waitUntil(lambda: len(win.project.timeline) == 3, timeout=5000)
    assert calls == [(1, False)]
    assert "3 plan(s)" in win.status.text()
    assert len(win.timeline.view.item_rects()) == 3


def test_main_window_reports_analysis_failure(qtbot: QtBot, tmp_path: Path) -> None:
    def failing(videos: list[VideoInfo], with_proxy: bool) -> Project:
        raise RuntimeError("ffmpeg a échoué")

    (tmp_path / "a.mp4").touch()
    win = MainWindow(analyze=failing, probe=lambda p: _info(p.name))
    qtbot.addWidget(win)
    win.import_panel.add_sources([tmp_path])
    win.start_analysis()
    qtbot.waitUntil(lambda: "Échec" in win.status.text(), timeout=5000)
    qtbot.waitUntil(win.analyze_button.isEnabled, timeout=5000)
    assert win.project.timeline == []


def test_export_button_needs_a_timeline_and_defaults_to_av1(qtbot: QtBot) -> None:
    win = MainWindow()
    qtbot.addWidget(win)
    assert not win.export_button.isEnabled()
    assert win.profile_combo.currentData() == "archivage-av1"
    win._on_analyzed(_project())
    assert win.export_button.isEnabled()


def test_export_runs_in_background_with_chosen_profile_and_file(
    qtbot: QtBot, tmp_path: Path
) -> None:
    calls: list[tuple[str, Path]] = []

    def fake_render(project: Project, profile: str, output: Path) -> Path:
        calls.append((profile, output))
        return output

    target = tmp_path / "out.mp4"
    win = MainWindow(render=fake_render, choose_output=lambda: target)
    qtbot.addWidget(win)
    win._on_analyzed(_project())
    win.profile_combo.setCurrentIndex(win.profile_combo.findData("whatsapp"))
    win.start_export()
    qtbot.waitUntil(lambda: "Exporté" in win.status.text(), timeout=5000)
    assert calls == [("whatsapp", target)]


def test_export_cancelled_or_failed_is_reported(qtbot: QtBot, tmp_path: Path) -> None:
    def failing(project: Project, profile: str, output: Path) -> Path:
        raise RuntimeError("disque plein")

    win = MainWindow(render=failing, choose_output=lambda: None)
    qtbot.addWidget(win)
    win._on_analyzed(_project())
    win.start_export()  # dialogue annulé : rien ne part
    assert "Exporté" not in win.status.text() and "Échec" not in win.status.text()
    win._choose_output = lambda: tmp_path / "o.mp4"
    win.start_export()
    qtbot.waitUntil(lambda: "Échec de l'export : disque plein" in win.status.text(), timeout=5000)
    qtbot.waitUntil(win.export_button.isEnabled, timeout=5000)
