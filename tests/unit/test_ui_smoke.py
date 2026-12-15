# SPDX-License-Identifier: GPL-3.0-or-later
from pytestqt.qtbot import QtBot

from videia.ui.main_window import MainWindow


def test_main_window_title(qtbot: QtBot) -> None:
    w = MainWindow()
    qtbot.addWidget(w)
    assert w.windowTitle() == "videia"


def test_main_window_hosts_import_panel(qtbot: QtBot) -> None:
    from videia.ui.import_panel import ImportPanel

    w = MainWindow()
    qtbot.addWidget(w)
    assert isinstance(w.centralWidget(), ImportPanel)
