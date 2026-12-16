# SPDX-License-Identifier: GPL-3.0-or-later
"""Musique de fond (US8) : recherche en ligne, fichier local, volume, crédit."""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from videia.core.music import (
    AUDIO_EXTENSIONS,
    DEFAULT_VOLUME,
    JamendoProvider,
    Music,
    MusicError,
    MusicProvider,
    MusicTrack,
    local_music,
)
from videia.core.music_ai import (
    GenerationRequest,
    MusicGenerator,
    generate_music,
    not_configured,
)
from videia.ui.workers import Worker

CLIENT_ID_ENV = "VIDEIA_JAMENDO_CLIENT_ID"


class MusicDialog(QDialog):
    def __init__(
        self,
        current: Music | None,
        download: Callable[[MusicTrack], Music],
        make_provider: Callable[[str], MusicProvider] = JamendoProvider,
        parent: QWidget | None = None,
        *,
        make_generator: Callable[[str], MusicGenerator] = not_configured,
        generate_dir: Path | None = None,
        suggestion: GenerationRequest | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Musique de fond")
        self.music = current
        self._download = download
        self._make_provider = make_provider
        self._tracks: list[MusicTrack] = []
        self._make_generator = make_generator
        self._generate_dir = generate_dir or Path.home() / ".cache" / "videia" / "musique"
        self._duration = suggestion.duration if suggestion else 60.0
        self._worker: Worker | None = None

        self.client_id = QLineEdit(os.environ.get(CLIENT_ID_ENV, ""))
        self.client_id.setPlaceholderText("Identifiant d'API Jamendo (gratuit)")
        self.client_id.setEchoMode(QLineEdit.EchoMode.Password)
        self.query = QLineEdit()
        self.query.setPlaceholderText("Mot-clé : calme, piano, voyage…")
        self.search_button = QPushButton("Rechercher")
        self.results = QListWidget()
        self.use_button = QPushButton("Utiliser la piste choisie")
        self.file_button = QPushButton("Fichier local…")
        self.remove_button = QPushButton("Retirer la musique")
        self.volume = QDoubleSpinBox()
        self.volume.setRange(0.0, 2.0)
        self.volume.setSingleStep(0.05)
        self.volume.setValue(current.volume if current else DEFAULT_VOLUME)
        self.ai_prompt = QLineEdit(suggestion.prompt if suggestion else "")
        self.ai_prompt.setPlaceholderText("Décrivez la musique : ambiance, instruments…")
        self.ai_key = QLineEdit()
        self.ai_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.ai_key.setPlaceholderText("Clé d'API du service de génération")
        self.ai_button = QPushButton("Générer par IA")
        self.ai_button.clicked.connect(self.generate)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setOpenExternalLinks(True)

        self.search_button.clicked.connect(self.search)
        self.query.returnPressed.connect(self.search)
        self.use_button.clicked.connect(self.use_selected)
        self.file_button.clicked.connect(self._choose_file)
        self.remove_button.clicked.connect(self.remove)
        self.volume.valueChanged.connect(self._on_volume)

        search_row = QHBoxLayout()
        search_row.addWidget(self.query)
        search_row.addWidget(self.search_button)
        action_row = QHBoxLayout()
        for b in (self.use_button, self.file_button, self.remove_button):
            action_row.addWidget(b)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.accept)
        form = QFormLayout()
        form.addRow("Identifiant API", self.client_id)
        form.addRow("Volume", self.volume)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addLayout(search_row)
        layout.addWidget(self.results)
        layout.addLayout(action_row)
        layout.addWidget(QLabel("Ou générer une musique par IA :"))
        layout.addWidget(self.ai_prompt)
        layout.addWidget(self.ai_key)
        layout.addWidget(self.ai_button)
        layout.addWidget(self.status)
        layout.addWidget(buttons)
        self._refresh_status()

    # --- état ---------------------------------------------------------------------

    def _refresh_status(self) -> None:
        if self.music is None:
            self.status.setText("Aucune musique.")
        else:
            credit = self.music.credit()
            self.status.setText(f"{self.music.path.name}" + (f"\n{credit}" if credit else ""))
        self.remove_button.setEnabled(self.music is not None)

    def _on_volume(self, value: float) -> None:
        if self.music is not None:
            self.music.volume = value

    def _busy(self, text: str) -> None:
        self.status.setText(text)
        for b in (self.search_button, self.use_button, self.file_button, self.ai_button):
            b.setEnabled(False)

    def _idle(self) -> None:
        for b in (self.search_button, self.use_button, self.file_button, self.ai_button):
            b.setEnabled(True)
        self._worker = None

    def _fail(self, message: str) -> None:
        self._idle()
        self._refresh_status()
        self.status.setText(f"Erreur : {message}")

    # --- recherche en ligne -----------------------------------------------------------

    def search(self) -> None:
        query = self.query.text().strip()
        if not query:
            self.status.setText("Saisissez un mot-clé.")
            return
        try:
            provider = self._make_provider(self.client_id.text())
        except MusicError as exc:
            self.status.setText(f"Erreur : {exc}")  # aucun appel réseau sans identifiant
            return
        worker = Worker(lambda _p: provider.search(query))
        worker.done.connect(self._on_results)
        worker.failed.connect(self._fail)
        self._worker = worker
        self._busy("Recherche en cours…")
        worker.start()

    def _on_results(self, result: object) -> None:
        self._idle()
        self._tracks = list(result)  # type: ignore[call-overload]
        self.results.clear()
        for t in self._tracks:
            minutes, seconds = divmod(int(t.duration), 60)
            QListWidgetItem(f"{t.title} — {t.artist} ({minutes}:{seconds:02d})", self.results)
        self._refresh_status()
        if not self._tracks:
            self.status.setText("Aucun résultat.")

    def use_selected(self) -> None:
        row = self.results.currentRow()
        if not 0 <= row < len(self._tracks):
            self.status.setText("Choisissez une piste dans la liste.")
            return
        track = self._tracks[row]
        worker = Worker(lambda _p: self._download(track))
        worker.done.connect(self._on_downloaded)
        worker.failed.connect(self._fail)
        self._worker = worker
        self._busy("Téléchargement…")
        worker.start()

    # --- génération par IA ------------------------------------------------------------

    def generate(self) -> None:
        try:
            request = GenerationRequest(self.ai_prompt.text(), self._duration)
            generator = self._make_generator(self.ai_key.text())
        except MusicError as exc:
            self.status.setText(f"Erreur : {exc}")  # aucun appel réseau
            return
        directory = self._generate_dir
        worker = Worker(lambda progress: generate_music(generator, request, directory, progress))
        worker.done.connect(self._on_downloaded)
        worker.failed.connect(self._fail)
        self._worker = worker
        self._busy("Génération de la musique (cela peut prendre une minute)…")
        worker.start()

    def _on_downloaded(self, result: object) -> None:
        self._idle()
        music = result
        assert isinstance(music, Music)
        music.volume = self.volume.value()
        self.music = music
        self._refresh_status()

    # --- fichier local / retrait ----------------------------------------------------------

    def _choose_file(self) -> None:
        patterns = " ".join(f"*{e}" for e in sorted(AUDIO_EXTENSIONS))
        name, _ = QFileDialog.getOpenFileName(
            self, "Choisir une musique", "", f"Audio ({patterns})"
        )
        if name:
            self.set_local_file(Path(name))

    def set_local_file(self, path: Path) -> None:
        try:
            music = local_music(path)
        except MusicError as exc:
            QMessageBox.warning(self, "videia", str(exc))
            self.status.setText(f"Erreur : {exc}")
            return
        music.volume = self.volume.value()
        self.music = music
        self._refresh_status()

    def remove(self) -> None:
        self.music = None
        self._refresh_status()
