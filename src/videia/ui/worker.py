# SPDX-License-Identifier: GPL-3.0-or-later
"""Exécution d'une tâche longue (ffmpeg) hors du fil de l'interface."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QThread, Signal


class Worker(QThread):
    succeeded = Signal(object)  # résultat de la tâche
    failed = Signal(str)  # message d'erreur

    def __init__(self, task: Callable[[], Any], parent: Any = None) -> None:
        super().__init__(parent)
        self._task = task

    def run(self) -> None:
        try:
            result = self._task()
        except Exception as exc:  # noqa: BLE001 - toute erreur est remontée à l'interface
            self.failed.emit(str(exc) or type(exc).__name__)
        else:
            self.succeeded.emit(result)
