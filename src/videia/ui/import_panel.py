# SPDX-License-Identifier: GPL-3.0-or-later
"""Panneau d'import vidéo (US1) : sélecteurs fichiers/dossiers, glisser-déposer, liste."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from videia.core.media import (
    VIDEO_EXTENSIONS,
    MediaProbeError,
    VideoInfo,
    find_videos,
    probe_video,
)

HEADERS = ["Fichier", "Codec", "Résolution", "FPS", "Durée", "Audio", "Proxy"]


def format_duration(seconds: float) -> str:
    total = int(round(seconds))
    return f"{total // 60:02d}:{total % 60:02d}"


class ImportPanel(QWidget):
    videos_changed = Signal()

    def __init__(
        self,
        probe: Callable[[Path], VideoInfo] = probe_video,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._probe = probe
        self._videos: list[VideoInfo] = []
        self.errors: list[str] = []
        self.setAcceptDrops(True)

        self.add_files_button = QPushButton("Ajouter des fichiers…")
        self.add_folder_button = QPushButton("Ajouter un dossier…")
        self.add_files_button.clicked.connect(self._choose_files)
        self.add_folder_button.clicked.connect(self._choose_folder)

        self.table = QTableWidget(0, len(HEADERS))
        self.table.setHorizontalHeaderLabels(HEADERS)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setStretchLastSection(True)

        self.status = QLabel("Glissez des vidéos ou un dossier ici.")

        buttons = QHBoxLayout()
        buttons.addWidget(self.add_files_button)
        buttons.addWidget(self.add_folder_button)
        buttons.addStretch()
        layout = QVBoxLayout(self)
        layout.addLayout(buttons)
        layout.addWidget(self.table)
        layout.addWidget(self.status)

    @property
    def videos(self) -> list[VideoInfo]:
        return list(self._videos)

    def add_sources(self, sources: Iterable[Path]) -> None:
        known = {v.path.resolve() for v in self._videos}
        self.errors = []
        added = 0
        for path in find_videos(sources):
            if path.resolve() in known:
                continue
            try:
                info = self._probe(path)
            except MediaProbeError as exc:
                self.errors.append(str(exc))
                continue
            self._append(info)
            known.add(path.resolve())
            added += 1
        parts = [f"{len(self._videos)} vidéo(s)"]
        if self.errors:
            parts.append(f"{len(self.errors)} erreur(s) : " + " ; ".join(self.errors))
        self.status.setText(" — ".join(parts))
        if added:
            self.videos_changed.emit()

    def set_videos(self, videos: Iterable[VideoInfo]) -> None:
        """Remplace la liste (ouverture d'un projet) sans re-sonder les fichiers."""
        self._videos = []
        self.table.setRowCount(0)
        for info in videos:
            self._append(info)
        self.status.setText(f"{len(self._videos)} vidéo(s)")

    def selected_video(self) -> VideoInfo | None:
        row = self.table.currentRow()
        return self._videos[row] if 0 <= row < len(self._videos) else None

    def set_proxy(self, path: Path, present: bool) -> None:
        for row, info in enumerate(self._videos):
            if info.path == path:
                self.table.setItem(
                    row, len(HEADERS) - 1, QTableWidgetItem("oui" if present else "non")
                )

    def _append(self, info: VideoInfo) -> None:
        self._videos.append(info)
        row = self.table.rowCount()
        self.table.insertRow(row)
        cells = [
            info.path.name,
            info.codec,
            f"{info.width}x{info.height}",
            f"{info.fps:.1f}",
            format_duration(info.duration),
            "oui" if info.has_audio else "non",
            "non",
        ]
        for col, text in enumerate(cells):
            self.table.setItem(row, col, QTableWidgetItem(text))

    def _choose_files(self) -> None:
        patterns = " ".join(f"*{e}" for e in sorted(VIDEO_EXTENSIONS))
        files, _ = QFileDialog.getOpenFileNames(
            self, "Ajouter des vidéos", "", f"Vidéos ({patterns})"
        )
        if files:
            self.add_sources(Path(f) for f in files)

    def _choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Ajouter un dossier")
        if folder:
            self.add_sources([Path(folder)])

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802
        paths = [Path(u.toLocalFile()) for u in event.mimeData().urls() if u.isLocalFile()]
        self.add_sources(paths)
        event.acceptProposedAction()
