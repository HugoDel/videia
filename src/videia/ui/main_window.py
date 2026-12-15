# SPDX-License-Identifier: GPL-3.0-or-later
"""Fenêtre principale (import vidéo)."""

from __future__ import annotations

from PySide6.QtWidgets import QMainWindow

from videia.ui.import_panel import ImportPanel


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("videia")
        self.setCentralWidget(ImportPanel())
