# SPDX-License-Identifier: GPL-3.0-or-later
"""Mixage audio (US12) : volume des vidéos, volume de la musique, baisse automatique."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QWidget,
)

from videia.core.music import DEFAULT_VOLUME, MAX_VOLUME, AudioMix, Music


def _spin(value: float) -> QDoubleSpinBox:
    box = QDoubleSpinBox()
    box.setRange(0.0, MAX_VOLUME)
    box.setSingleStep(0.05)
    box.setDecimals(2)
    box.setValue(value)
    return box


class MixDialog(QDialog):
    def __init__(self, mix: AudioMix, music: Music | None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Mixage audio")
        self.video_volume = _spin(mix.video_volume)
        self.music_volume = _spin(music.volume if music else DEFAULT_VOLUME)
        self.music_volume.setEnabled(music is not None)
        self.ducking = QCheckBox("Baisser la musique quand les vidéos font du bruit")
        self.ducking.setChecked(mix.ducking)
        self.ducking.setEnabled(music is not None)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form = QFormLayout(self)
        form.addRow("Volume des vidéos", self.video_volume)
        form.addRow("Volume de la musique", self.music_volume)
        form.addRow(self.ducking)
        form.addRow(buttons)

    def selected_mix(self) -> AudioMix:
        return AudioMix(self.video_volume.value(), self.ducking.isChecked())

    def selected_music_volume(self) -> float:
        return self.music_volume.value()
