# SPDX-License-Identifier: GPL-3.0-or-later
"""Réglage des titres lieu/date (US7) : activation, placement, lieu de chaque clip."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from videia.core.media import VideoInfo
from videia.core.titles import MAX_TITLE_DURATION, POSITIONS, TitleStyle, format_date


class TitlesDialog(QDialog):
    def __init__(
        self,
        style: TitleStyle | None,
        videos: Sequence[VideoInfo],
        places: Mapping[Path, str],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Titres lieu et date")
        current = style or TitleStyle()
        self._videos = list(videos)
        self.enabled = QCheckBox("Afficher un titre au début de chaque séquence")
        self.enabled.setChecked(style is not None)
        self.position = QComboBox()
        for key, (label, _h, _v) in POSITIONS.items():
            self.position.addItem(label, key)
        self.position.setCurrentIndex(self.position.findData(current.position))
        self.two_lines = QCheckBox("Lieu et date sur deux lignes")
        self.two_lines.setChecked(current.two_lines)
        self.duration = QDoubleSpinBox()
        self.duration.setRange(0.5, MAX_TITLE_DURATION)
        self.duration.setSingleStep(0.5)
        self.duration.setSuffix(" s")
        self.duration.setValue(current.duration)
        self.table = QTableWidget(len(self._videos), 3)
        self.table.setHorizontalHeaderLabels(["Clip", "Date", "Lieu (modifiable)"])
        for row, info in enumerate(self._videos):
            for col, text in enumerate((info.path.name, format_date(info.shot_at) or "—")):
                item = QTableWidgetItem(text)
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table.setItem(row, col, item)
            self.table.setItem(row, 2, QTableWidgetItem(places.get(info.path, "")))
        self.table.horizontalHeader().setStretchLastSection(True)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form = QFormLayout()
        form.addRow(self.enabled)
        form.addRow("Placement", self.position)
        form.addRow(self.two_lines)
        form.addRow("Durée d'affichage", self.duration)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self.table)
        layout.addWidget(buttons)

    def selected_style(self) -> TitleStyle | None:
        if not self.enabled.isChecked():
            return None
        return TitleStyle(
            str(self.position.currentData()), self.two_lines.isChecked(), self.duration.value()
        )

    def selected_places(self) -> dict[Path, str]:
        places: dict[Path, str] = {}
        for row, info in enumerate(self._videos):
            item = self.table.item(row, 2)
            text = item.text().strip() if item else ""
            if text:
                places[info.path] = text
        return places
