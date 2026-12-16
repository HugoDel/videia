# SPDX-License-Identifier: GPL-3.0-or-later
"""Aperçu (lecteur) : lit la timeline plan après plan, à partir des proxies si présents.

L'aperçu montre les plans et leur enchaînement ; les transitions, titres et la musique ne
sont visibles/audibles qu'à l'export.
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

try:  # QtMultimedia peut manquer de bibliothèques système (ex. libva sous Linux minimal)
    from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
    from PySide6.QtMultimediaWidgets import QVideoWidget

    MULTIMEDIA_ERROR = ""
except ImportError as exc:  # pragma: no cover - dépend de la machine
    QAudioOutput = QMediaPlayer = QVideoWidget = None  # type: ignore[assignment,misc]
    MULTIMEDIA_ERROR = str(exc)

from videia.core.project import Project
from videia.core.timeline import locate, offsets, total_duration

END_MARGIN_MS = 30  # on passe au plan suivant un peu avant sa fin pour éviter les à-coups


class PreviewController(QObject):
    """Logique de lecture, indépendante du widget : `player` suit l'API de QMediaPlayer."""

    position_changed = Signal(float)  # position sur la timeline (s)
    state_changed = Signal(bool)  # True = en lecture
    error = Signal(str)

    def __init__(self, player: Any, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._player = player
        self._project = Project(name="")
        self._index = -1
        self._playing = False
        self._pending_seek_ms: int | None = None
        player.positionChanged.connect(self._on_position)
        player.mediaStatusChanged.connect(self._on_status)
        player.errorOccurred.connect(lambda _e, text="": self.error.emit(str(text)))

    # --- données --------------------------------------------------------------------

    def set_project(self, project: Project) -> None:
        self._project = project
        if self._index >= len(project.timeline):
            self.stop()

    @property
    def playing(self) -> bool:
        return self._playing

    @property
    def current_index(self) -> int:
        return self._index

    # --- commandes ------------------------------------------------------------------

    def seek(self, seconds: float) -> None:
        found = locate(self._project.timeline, seconds)
        if found is None:
            return
        index, source_time = found
        self._load(index, int(source_time * 1000))

    def play(self) -> None:
        if not self._project.timeline:
            return
        if self._index < 0:
            self._load(0, int(self._project.timeline[0].start * 1000))
        self._playing = True
        self._player.play()
        self.state_changed.emit(True)

    def pause(self) -> None:
        self._playing = False
        self._player.pause()
        self.state_changed.emit(False)

    def toggle(self) -> None:
        self.pause() if self._playing else self.play()

    def stop(self) -> None:
        self._playing = False
        self._index = -1
        self._player.stop()
        self.state_changed.emit(False)

    # --- interne --------------------------------------------------------------------

    def _load(self, index: int, position_ms: int) -> None:
        item = self._project.timeline[index]
        clip = self._project.clips[item.clip]
        if index != self._index:
            self._index = index
            self._pending_seek_ms = position_ms
            self._player.setSource(QUrl.fromLocalFile(str(clip.edit_path)))
            if self._playing:
                self._player.play()
        else:
            self._player.setPosition(position_ms)

    def _on_status(self, status: Any) -> None:
        if self._pending_seek_ms is not None and getattr(status, "name", str(status)) in (
            "LoadedMedia",
            "BufferedMedia",
        ):
            ms, self._pending_seek_ms = self._pending_seek_ms, None
            self._player.setPosition(ms)

    def _on_position(self, position_ms: int) -> None:
        if self._index < 0 or self._pending_seek_ms is not None:
            return
        timeline = self._project.timeline
        item = timeline[self._index]
        source_end_ms = int(item.end * 1000)
        if self._playing and position_ms >= source_end_ms - END_MARGIN_MS:
            if self._index + 1 < len(timeline):
                nxt = timeline[self._index + 1]
                if nxt.clip == item.clip and abs(nxt.start - item.end) < 0.05:
                    self._index += 1  # plans contigus du même clip : lecture continue
                else:
                    self._load(self._index + 1, int(nxt.start * 1000))
            else:
                self.pause()
                self._index = -1
            return
        start = offsets(timeline)[self._index]
        seconds = start + max(0.0, position_ms / 1000 - item.start)
        self.position_changed.emit(min(seconds, total_duration(timeline)))


class PreviewPanel(QWidget):
    position_changed = Signal(float)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.play_button = QPushButton("▶ Lecture")
        self.label = QLabel("Aperçu avec les proxies. Transitions, titres et musique : à l'export.")
        self.label.setWordWrap(True)
        if QMediaPlayer is None:
            self.controller = None
            self.play_button.setEnabled(False)
            self.label.setText(f"Aperçu indisponible (QtMultimedia : {MULTIMEDIA_ERROR})")
            layout = QVBoxLayout(self)
            layout.addWidget(self.label)
            return
        self.video = QVideoWidget()
        self.video.setMinimumSize(320, 180)
        self._player = QMediaPlayer(self)
        self._audio = QAudioOutput(self)
        self._player.setAudioOutput(self._audio)
        self._player.setVideoOutput(self.video)
        self.controller = PreviewController(self._player, self)
        self.play_button.clicked.connect(self.controller.toggle)
        self.controller.state_changed.connect(
            lambda playing: self.play_button.setText("⏸ Pause" if playing else "▶ Lecture")
        )
        self.controller.error.connect(
            lambda text: self.label.setText(f"Lecture impossible : {text}")
        )
        self.controller.position_changed.connect(self.position_changed)
        row = QHBoxLayout()
        row.addWidget(self.play_button)
        row.addStretch()
        layout = QVBoxLayout(self)
        layout.addWidget(self.video, 1)
        layout.addLayout(row)
        layout.addWidget(self.label)

    def set_project(self, project: Project) -> None:
        if self.controller is None:
            return
        self.controller.set_project(project)
        self.play_button.setEnabled(bool(project.timeline))

    def seek(self, seconds: float) -> None:
        if self.controller is not None:
            self.controller.seek(seconds)
