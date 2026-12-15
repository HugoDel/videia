# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path

import pytest
from pytestqt.qtbot import QtBot

from videia.core.project import Clip, Project, TimelineItem
from videia.core.timeline import total_duration
from videia.ui.timeline_panel import TimelinePanel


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
