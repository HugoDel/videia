# SPDX-License-Identifier: GPL-3.0-or-later
"""Choix de la transition entre plans (US6)."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QWidget,
)

from videia.core.transitions import KINDS, MAX_DURATION, Transition


class TransitionDialog(QDialog):
    def __init__(self, current: Transition, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Transition")
        self.kinds = QComboBox()
        for key, (label, _filter) in KINDS.items():
            self.kinds.addItem(label, key)
        self.kinds.setCurrentIndex(self.kinds.findData(current.kind))
        self.duration = QDoubleSpinBox()
        self.duration.setRange(0.1, MAX_DURATION)
        self.duration.setSingleStep(0.1)
        self.duration.setSuffix(" s")
        self.duration.setValue(current.duration)
        self.kinds.currentIndexChanged.connect(self._sync)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form = QFormLayout(self)
        form.addRow("Type", self.kinds)
        form.addRow("Durée", self.duration)
        form.addRow(buttons)
        self._sync()

    def _sync(self) -> None:
        self.duration.setEnabled(self.kinds.currentData() != "none")

    def selected(self) -> Transition:
        return Transition(str(self.kinds.currentData()), self.duration.value())
