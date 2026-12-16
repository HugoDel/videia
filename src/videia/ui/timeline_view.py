# SPDX-License-Identifier: GPL-3.0-or-later
"""Frise de la timeline (US3) : un bloc par plan, largeur proportionnelle à la durée."""

from __future__ import annotations

from PySide6.QtCore import QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPaintEvent
from PySide6.QtWidgets import QWidget

from videia.core.project import Project
from videia.core.timeline import item_duration, offsets, total_duration

MARGIN = 6
DRAG_THRESHOLD = 5  # pixels avant qu'un clic devienne un glisser-déposer
TRACK_HEIGHT = 56


class TimelineView(QWidget):
    selection_changed = Signal(int)  # index du plan sélectionné, -1 si aucun
    playhead_changed = Signal(float)  # position (s) sur la timeline
    item_moved = Signal(int, int)  # (indice d'origine, indice de destination)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._project = Project(name="")
        self._selected = -1
        self._playhead = 0.0
        self._press_index = -1
        self._press_x = 0.0
        self._drop_index = -1  # >= 0 pendant un glisser-déposer
        self.setMinimumHeight(TRACK_HEIGHT + 2 * MARGIN)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(600, TRACK_HEIGHT + 2 * MARGIN)

    # -- données
    def set_project(self, project: Project) -> None:
        self._project = project
        self._selected = (
            -1 if not project.timeline else min(self._selected, len(project.timeline) - 1)
        )
        self._playhead = min(self._playhead, total_duration(project.timeline))
        self.update()

    def refresh(self) -> None:
        """À appeler après modification de la timeline du projet."""
        self.set_project(self._project)

    @property
    def selected(self) -> int:
        return self._selected

    @property
    def playhead(self) -> float:
        return self._playhead

    def select(self, index: int) -> None:
        index = index if 0 <= index < len(self._project.timeline) else -1
        if index != self._selected:
            self._selected = index
            self.selection_changed.emit(index)
        self.update()

    def set_playhead(self, seconds: float) -> None:
        self._playhead = max(0.0, min(seconds, total_duration(self._project.timeline)))
        self.playhead_changed.emit(self._playhead)
        self.update()

    # -- géométrie
    def _scale(self) -> float:
        """Pixels par seconde."""
        total = total_duration(self._project.timeline)
        return (self.width() - 2 * MARGIN) / total if total > 0 else 0.0

    def item_rects(self) -> list[QRect]:
        scale = self._scale()
        rects = []
        for item, start in zip(
            self._project.timeline, offsets(self._project.timeline), strict=True
        ):
            x = MARGIN + round(start * scale)
            w = max(2, round(item_duration(item) * scale) - 1)
            rects.append(QRect(x, MARGIN, w, TRACK_HEIGHT))
        return rects

    def seconds_at(self, x: float) -> float:
        scale = self._scale()
        return (x - MARGIN) / scale if scale > 0 else 0.0

    def index_at_seconds(self, seconds: float) -> int:
        """Plan qui contient l'instant `seconds` de la timeline, -1 si aucun."""
        for i, (item, start) in enumerate(
            zip(self._project.timeline, offsets(self._project.timeline), strict=True)
        ):
            if start <= seconds < start + item_duration(item):
                return i
        return -1

    def index_at(self, x: float) -> int:
        for i, rect in enumerate(self.item_rects()):
            if rect.left() <= x <= rect.right() + 1:
                return i
        return -1

    # -- interaction
    def drop_index_at(self, x: float) -> int:
        """Indice de destination d'un plan lâché en `x` (borné aux extrémités)."""
        rects = self.item_rects()
        if not rects:
            return -1
        if x <= rects[0].left():
            return 0
        if x >= rects[-1].right():
            return len(rects) - 1
        return max(0, self.index_at(x))

    @property
    def dragging(self) -> bool:
        return self._drop_index >= 0

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton:
            return
        x = event.position().x()
        self._press_index = self.index_at(x)
        self._press_x = x
        self._drop_index = -1
        self.select(self._press_index)
        self.set_playhead(self.seconds_at(x))

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._press_index < 0 or not event.buttons() & Qt.MouseButton.LeftButton:
            return
        x = event.position().x()
        if self.dragging or abs(x - self._press_x) >= DRAG_THRESHOLD:
            self._drop_index = self.drop_index_at(x)
            self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton:
            return
        source, target = self._press_index, self._drop_index
        self._press_index, self._drop_index = -1, -1
        self.update()
        if source >= 0 and target >= 0 and target != source:
            self.item_moved.emit(source, target)

    # -- dessin
    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#222"))
        for i, (item, rect) in enumerate(
            zip(self._project.timeline, self.item_rects(), strict=True)
        ):
            hue = (item.clip * 67) % 360
            painter.fillRect(rect, QColor.fromHsv(hue, 120, 200))
            if i == self._selected:
                painter.setPen(QColor("white"))
                painter.drawRect(rect.adjusted(0, 0, -1, -1))
            name = self._project.clips[item.clip].path.name
            painter.setPen(QColor("black"))
            painter.drawText(
                rect.adjusted(3, 2, -3, -2),
                Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft,
                f"{name}\n{item_duration(item):.1f} s" if rect.width() > 50 else "",
            )
        if self.dragging:
            rects = self.item_rects()
            target = rects[self._drop_index]
            moving_right = self._drop_index > self._press_index
            edge = target.right() + 1 if moving_right else target.left()
            painter.setPen(QColor("yellow"))
            painter.drawLine(edge, 0, edge, self.height())
        scale = self._scale()
        if scale > 0:
            x = MARGIN + round(self._playhead * scale)
            painter.setPen(QColor("red"))
            painter.drawLine(x, 0, x, self.height())
        painter.end()
