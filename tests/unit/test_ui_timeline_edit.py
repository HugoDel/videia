# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from pytestqt.qtbot import QtBot

from videia.core.project import Clip, Project, TimelineItem
from videia.core.timeline import total_duration
from videia.ui.timeline_panel import TimelinePanel

LEFT = Qt.MouseButton.LeftButton
NOMOD = Qt.KeyboardModifier.NoModifier


def _panel(qtbot: QtBot) -> TimelinePanel:
    clip = Clip(Path("a.mp4"), "h264", 1920, 1080, 25.0, 10.0, True)
    tl = [TimelineItem(0, 0.0, 2.0), TimelineItem(0, 2.0, 6.0), TimelineItem(0, 6.0, 10.0)]
    panel = TimelinePanel()
    qtbot.addWidget(panel)
    panel.resize(606, 120)
    panel.set_project(Project("p", [clip], tl))
    return panel


def test_buttons_follow_selection(qtbot: QtBot) -> None:
    p = _panel(qtbot)
    assert not p.delete_button.isEnabled() and not p.undo_button.isEnabled()
    p.view.select(0)
    assert p.delete_button.isEnabled() and p.right_button.isEnabled()
    assert not p.left_button.isEnabled()
    p.view.select(2)
    assert p.left_button.isEnabled() and not p.right_button.isEnabled()


def test_cut_at_playhead_then_undo(qtbot: QtBot) -> None:
    p = _panel(qtbot)
    p.view.set_playhead(4.0)
    p.cut_button.click()
    assert [(t.start, t.end) for t in p.project.timeline] == [
        (0.0, 2.0), (2.0, 4.0), (4.0, 6.0), (6.0, 10.0),
    ]  # fmt: skip
    p.undo_button.click()
    assert len(p.project.timeline) == 3 and not p.undo_button.isEnabled()


def test_cut_on_junction_reports_error_and_keeps_timeline(qtbot: QtBot) -> None:
    p = _panel(qtbot)
    p.view.set_playhead(2.0)
    with qtbot.waitSignal(p.error):
        p.cut_button.click()
    assert len(p.project.timeline) == 3


def test_move_selected_follows_the_item(qtbot: QtBot) -> None:
    p = _panel(qtbot)
    p.view.select(0)
    p.right_button.click()
    assert [t.start for t in p.project.timeline] == [2.0, 0.0, 6.0]
    assert p.view.selected == 1
    p.left_button.click()
    assert p.project.timeline[0].start == 0.0


def test_delete_selected_closes_gap_and_undo_restores(qtbot: QtBot) -> None:
    p = _panel(qtbot)
    p.view.select(1)
    with qtbot.waitSignal(p.timeline_changed):
        p.delete_button.click()
    assert total_duration(p.project.timeline) == pytest.approx(6.0)
    assert len(p.project.timeline) == 2
    p.undo_button.click()
    assert total_duration(p.project.timeline) == pytest.approx(10.0)


def _drag(qtbot: QtBot, p: TimelinePanel, from_x: int, to_x: int) -> None:
    from PySide6.QtCore import QPoint
    from PySide6.QtTest import QTest

    view = p.view
    y = 20
    QTest.mousePress(view, LEFT, NOMOD, QPoint(from_x, y))
    QTest.mouseMove(view, QPoint((from_x + to_x) // 2, y))
    QTest.mouseMove(view, QPoint(to_x, y))
    QTest.mouseRelease(view, LEFT, NOMOD, QPoint(to_x, y))


def test_drag_first_item_to_the_end_reorders_and_is_undoable(qtbot: QtBot) -> None:
    p = _panel(qtbot)
    first = p.project.timeline[0]
    rects = p.view.item_rects()
    _drag(qtbot, p, rects[0].center().x(), rects[2].center().x())
    assert p.project.timeline[-1] == first and len(p.project.timeline) == 3
    assert p.view.selected == 2
    assert total_duration(p.project.timeline) == 10.0
    p.undo_button.click()
    assert p.project.timeline[0] == first


def test_drag_last_item_to_the_left_of_everything_goes_first(qtbot: QtBot) -> None:
    p = _panel(qtbot)
    last = p.project.timeline[-1]
    rects = p.view.item_rects()
    _drag(qtbot, p, rects[2].center().x(), 0)  # au-delà du bord gauche
    assert p.project.timeline[0] == last


def test_plain_click_still_selects_and_moves_playhead_without_reordering(qtbot: QtBot) -> None:
    from PySide6.QtCore import QPoint
    from PySide6.QtTest import QTest

    p = _panel(qtbot)
    before = list(p.project.timeline)
    x = p.view.item_rects()[1].center().x()
    QTest.mouseClick(p.view, LEFT, NOMOD, QPoint(x, 20))
    QTest.mouseClick(p.view, LEFT, NOMOD, QPoint(x + 2, 20))
    assert p.view.selected == 1 and p.project.timeline == before and not p.undo_button.isEnabled()
    assert p.view.playhead > 0


def test_small_wobble_is_a_click_not_a_drag_and_drop_on_itself_is_ignored(qtbot: QtBot) -> None:
    p = _panel(qtbot)
    before = list(p.project.timeline)
    rects = p.view.item_rects()
    x = rects[1].center().x()
    _drag(qtbot, p, x, x + 3)  # sous le seuil
    _drag(qtbot, p, x, x + 8)  # au-dessus du seuil mais reste dans le même plan
    assert p.project.timeline == before and not p.undo_button.isEnabled()
