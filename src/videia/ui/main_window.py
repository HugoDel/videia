# SPDX-License-Identifier: GPL-3.0-or-later
"""Fenêtre principale (coquille vide)."""

from __future__ import annotations

from PySide6.QtWidgets import QMainWindow


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("videia")
