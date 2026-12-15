# SPDX-License-Identifier: GPL-3.0-or-later
from pytestqt.qtbot import QtBot

from videia.ui.main_window import MainWindow


def test_main_window_title(qtbot: QtBot) -> None:
    w = MainWindow()
    qtbot.addWidget(w)
    assert w.windowTitle() == "videia"
