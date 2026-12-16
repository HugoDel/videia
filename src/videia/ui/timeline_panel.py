# SPDX-License-Identifier: GPL-3.0-or-later
"""Timeline éditable (US4) : frise + boutons Couper / Déplacer / Supprimer / Annuler."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from videia.core.project import Project, TimelineItem
from videia.core.timeline import TimelineError, delete_item, move_item, split_at
from videia.ui.timeline_view import TimelineView


class TimelinePanel(QWidget):
    timeline_changed = Signal()
    error = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.project = Project(name="")
        self._undo: list[list[TimelineItem]] = []
        self.view = TimelineView()
        self.cut_button = QPushButton("Couper")
        self.left_button = QPushButton("◀ Déplacer")
        self.right_button = QPushButton("Déplacer ▶")
        self.delete_button = QPushButton("Supprimer")
        self.undo_button = QPushButton("Annuler")
        self.cut_button.clicked.connect(self.cut)
        self.left_button.clicked.connect(lambda: self.move_selected(-1))
        self.right_button.clicked.connect(lambda: self.move_selected(1))
        self.delete_button.clicked.connect(self.delete_selected)
        self.undo_button.clicked.connect(self.undo)
        self.view.selection_changed.connect(lambda _i: self._update_buttons())
        self.view.item_moved.connect(self.move_item_to)
        QShortcut(QKeySequence(Qt.Key.Key_Delete), self, self.delete_selected)
        QShortcut(QKeySequence.StandardKey.Undo, self, self.undo)

        row = QHBoxLayout()
        for b in (self.cut_button, self.left_button, self.right_button, self.delete_button):
            row.addWidget(b)
        row.addStretch()
        row.addWidget(self.undo_button)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(row)
        layout.addWidget(self.view)
        self._update_buttons()

    def set_project(self, project: Project) -> None:
        self.project = project
        self._undo.clear()
        self.view.set_project(project)
        self._update_buttons()

    def _update_buttons(self) -> None:
        sel, n = self.view.selected, len(self.project.timeline)
        self.cut_button.setEnabled(n > 0)
        self.delete_button.setEnabled(sel >= 0)
        self.left_button.setEnabled(sel > 0)
        self.right_button.setEnabled(0 <= sel < n - 1)
        self.undo_button.setEnabled(bool(self._undo))

    def _apply(self, new_timeline: list[TimelineItem], select: int) -> None:
        self._undo.append(list(self.project.timeline))
        self.project.timeline = new_timeline
        self.view.refresh()
        self.view.select(select)
        self._update_buttons()
        self.timeline_changed.emit()

    def cut(self) -> None:
        try:
            new = split_at(self.project.timeline, self.view.playhead)
        except TimelineError as exc:
            self.error.emit(str(exc))
            return
        before = self.view.index_at_seconds(self.view.playhead)
        self._apply(new, before)

    def move_selected(self, delta: int) -> None:
        sel = self.view.selected
        try:
            new = move_item(self.project.timeline, sel, sel + delta)
        except TimelineError as exc:
            self.error.emit(str(exc))
            return
        self._apply(new, sel + delta)

    def replace_timeline(self, new_timeline: list[TimelineItem]) -> None:
        """Remplace la timeline (ex. sélection des meilleurs plans) ; annulable."""
        self._apply(new_timeline, min(max(self.view.selected, 0), len(new_timeline) - 1))

    def move_item_to(self, index: int, new_index: int) -> None:
        """Glisser-déposer d'un plan (même opération que les boutons, donc annulable)."""
        try:
            new = move_item(self.project.timeline, index, new_index)
        except TimelineError as exc:
            self.error.emit(str(exc))
            return
        self._apply(new, new_index)

    def delete_selected(self) -> None:
        sel = self.view.selected
        try:
            new = delete_item(self.project.timeline, sel)
        except TimelineError as exc:
            self.error.emit(str(exc))
            return
        self._apply(new, min(sel, len(new) - 1))

    def undo(self) -> None:
        if not self._undo:
            return
        self.project.timeline = self._undo.pop()
        self.view.refresh()
        self._update_buttons()
        self.timeline_changed.emit()
