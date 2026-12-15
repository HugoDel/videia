# SPDX-License-Identifier: GPL-3.0-or-later
"""Proposition de création de proxies à l'import (US14)."""

from __future__ import annotations

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QVBoxLayout, QWidget

from videia.core.proxy import ProxyPlan, format_bytes


class ProxyOfferDialog(QDialog):
    def __init__(self, plan: ProxyPlan, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Créer des proxies de montage ?")
        n = len(plan.todo)
        self.message = QLabel(
            f"{n} vidéo(s) peuvent être converties en proxy 720p (DNxHR LB) pour un montage "
            "fluide ; l'export utilisera toujours les originaux.\n"
            f"Espace disque requis : {format_bytes(plan.needed_bytes)} "
            f"(disponible : {format_bytes(plan.free_bytes)})."
        )
        self.message.setWordWrap(True)
        self.warning = QLabel("Espace disque insuffisant : libérez de la place.")
        self.warning.setVisible(not plan.enough_space)
        self.buttons = QDialogButtonBox()
        self.accept_button = self.buttons.addButton(
            "Créer les proxies", QDialogButtonBox.ButtonRole.AcceptRole
        )
        self.buttons.addButton("Plus tard", QDialogButtonBox.ButtonRole.RejectRole)
        self.accept_button.setEnabled(plan.enough_space)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(self.message)
        layout.addWidget(self.warning)
        layout.addWidget(self.buttons)
