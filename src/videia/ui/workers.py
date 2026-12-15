# SPDX-License-Identifier: GPL-3.0-or-later
"""Exécution d'une tâche longue (ffmpeg) hors du fil de l'interface."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QThread, Signal

ProgressCallback = Callable[[int, int], None]


class Worker(QThread):
    done = Signal(object)
    failed = Signal(str)
    progress = Signal(int, int)

    def __init__(self, fn: Callable[[ProgressCallback], object]) -> None:
        super().__init__()
        self._fn = fn

    def run(self) -> None:
        try:
            result = self._fn(self.progress.emit)
        except Exception as exc:  # noqa: BLE001 - toute erreur doit remonter à l'UI
            self.failed.emit(str(exc) or exc.__class__.__name__)
        else:
            self.done.emit(result)
