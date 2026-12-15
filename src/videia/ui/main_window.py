# SPDX-License-Identifier: GPL-3.0-or-later
"""Fenêtre principale : import, analyse, timeline."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from videia.core.analysis import analyze_videos
from videia.core.media import VideoInfo
from videia.core.project import Project
from videia.core.proxy import ProxyCache
from videia.core.timeline import total_duration
from videia.ui.import_panel import ImportPanel
from videia.ui.timeline_panel import TimelinePanel
from videia.ui.worker import Worker

DEFAULT_PROXY_DIR = Path.home() / ".videia" / "proxies"


class MainWindow(QMainWindow):
    def __init__(
        self,
        analyze: Callable[[list[VideoInfo], bool], Project] | None = None,
        probe: Callable[[Path], VideoInfo] | None = None,
    ) -> None:
        super().__init__()
        self.setWindowTitle("videia")
        self._analyze = analyze or self._default_analyze
        self.project = Project(name="Sans titre")
        self._worker: Worker | None = None

        self.import_panel = ImportPanel(probe) if probe else ImportPanel()
        self.analyze_button = QPushButton("Analyser et créer la timeline")
        self.proxy_checkbox = QCheckBox("Créer des proxies 720p (plus lent à l'import)")
        self.status = QLabel("Importez des vidéos puis lancez l'analyse.")
        self.timeline = TimelinePanel()
        self.timeline.timeline_changed.connect(self._show_summary)
        self.timeline.error.connect(self.status.setText)

        self.analyze_button.clicked.connect(self.start_analysis)
        self.import_panel.videos_changed.connect(self._update_buttons)

        row = QHBoxLayout()
        row.addWidget(self.analyze_button)
        row.addWidget(self.proxy_checkbox)
        row.addStretch()
        central = QWidget()
        layout = QVBoxLayout(central)
        layout.addWidget(self.import_panel, 1)
        layout.addLayout(row)
        layout.addWidget(self.timeline)
        layout.addWidget(self.status)
        self.setCentralWidget(central)
        self._update_buttons()

    @staticmethod
    def _default_analyze(videos: list[VideoInfo], with_proxy: bool) -> Project:
        cache = ProxyCache(DEFAULT_PROXY_DIR) if with_proxy else None
        return analyze_videos("Sans titre", videos, proxy_cache=cache)

    def _busy(self) -> bool:
        return self._worker is not None and self._worker.isRunning()

    def _update_buttons(self) -> None:
        self.analyze_button.setEnabled(bool(self.import_panel.videos) and not self._busy())

    def start_analysis(self) -> None:
        videos = self.import_panel.videos
        if not videos or self._busy():
            return
        with_proxy = self.proxy_checkbox.isChecked()
        self.status.setText("Analyse en cours…")
        self._worker = Worker(lambda: self._analyze(videos, with_proxy))
        self._worker.succeeded.connect(self._on_analyzed)
        self._worker.failed.connect(self._on_analysis_failed)
        self._worker.finished.connect(self._update_buttons)
        self._update_buttons()
        self._worker.start()

    def _on_analyzed(self, project: Project) -> None:
        self.project = project
        self.timeline.set_project(project)
        self._show_summary()

    def _show_summary(self) -> None:
        tl = self.project.timeline
        self.status.setText(f"{len(tl)} plan(s), {total_duration(tl):.1f} s")

    def _on_analysis_failed(self, message: str) -> None:
        self.status.setText(f"Échec de l'analyse : {message}")

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        if self._worker is not None:
            self._worker.wait()
        super().closeEvent(event)
