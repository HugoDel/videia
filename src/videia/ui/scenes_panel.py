# SPDX-License-Identifier: GPL-3.0-or-later
"""Affichage des scènes détectées (US2)."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QAbstractItemView,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from videia.core.scenes import Scene
from videia.ui.import_panel import format_duration

HEADERS = ["Clip", "Scène", "Début", "Fin", "Durée"]


class ScenesPanel(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.table = QTableWidget(0, len(HEADERS))
        self.table.setHorizontalHeaderLabels(HEADERS)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        layout = QVBoxLayout(self)
        layout.addWidget(self.table)

    def show_scenes(self, scenes_by_clip: dict[str, list[Scene]]) -> None:
        self.table.setRowCount(0)
        for clip, scenes in scenes_by_clip.items():
            for s in scenes:
                row = self.table.rowCount()
                self.table.insertRow(row)
                cells = [
                    clip,
                    str(s.index + 1),
                    format_duration(s.start),
                    format_duration(s.end),
                    f"{s.duration:.1f} s",
                ]
                for col, text in enumerate(cells):
                    self.table.setItem(row, col, QTableWidgetItem(text))
