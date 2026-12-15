# SPDX-License-Identifier: GPL-3.0-or-later
"""Choix du profil d'export (US13) ; AV1 proposé par défaut."""

from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QLabel, QVBoxLayout, QWidget

from videia.core.export import DEFAULT_PROFILE, PROFILES


class ExportDialog(QDialog):
    def __init__(self, clip_name: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Exporter")
        self.profiles = QComboBox()
        for p in PROFILES.values():
            self.profiles.addItem(p.label, p.key)
        self.profiles.setCurrentIndex(self.profiles.findData(DEFAULT_PROFILE))
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"Exporter l'original de : {clip_name}"))
        layout.addWidget(self.profiles)
        layout.addWidget(buttons)

    def selected_profile(self) -> str:
        return str(self.profiles.currentData())
