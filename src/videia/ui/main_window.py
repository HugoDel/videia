# SPDX-License-Identifier: GPL-3.0-or-later
"""Fenêtre principale : import, proxies (US14), scènes (US2), projet (US10), export (US13)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QStandardPaths, Qt, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QDockWidget,
    QFileDialog,
    QInputDialog,
    QMainWindow,
    QMessageBox,
    QProgressBar,
)

from videia.core.analysis import detect_all, timeline_from_scenes
from videia.core.export import export_file, get_profile
from videia.core.media import VideoInfo, probe_video
from videia.core.music import AudioMix, Music, MusicTrack, download_track
from videia.core.music_ai import suggest_prompt
from videia.core.music_elevenlabs import make_elevenlabs
from videia.core.project import (
    Project,
    ProjectError,
    TimelineItem,
    load_project,
    project_from_videos,
    save_project,
    videos_from_project,
)
from videia.core.proxy import ProxyCache, ProxyLink, ProxyPlan, plan_proxies
from videia.core.quality import score_items, select_best
from videia.core.render import render_project
from videia.core.scenes import Scene, detect_scenes
from videia.core.titles import Geocoder, NominatimGeocoder, TitleStyle
from videia.core.transitions import KINDS, Transition
from videia.ui.export_dialog import ExportDialog
from videia.ui.import_panel import ImportPanel
from videia.ui.mix_dialog import MixDialog
from videia.ui.music_dialog import MusicDialog
from videia.ui.preview_panel import PreviewPanel
from videia.ui.proxy_dialog import ProxyOfferDialog
from videia.ui.scenes_panel import ScenesPanel
from videia.ui.timeline_panel import TimelinePanel
from videia.ui.titles_dialog import TitlesDialog
from videia.ui.transition_dialog import TransitionDialog
from videia.ui.workers import ProgressCallback, Worker

PROJECT_FILTER = "Projet videia (*.json)"


def default_cache_dir() -> Path:
    base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.CacheLocation)
    return Path(base or Path.home() / ".cache" / "videia") / "proxies"


class MainWindow(QMainWindow):
    # (type de tâche, message d'erreur — vide si succès)
    task_done = Signal(str, str)

    def __init__(
        self,
        *,
        cache_dir: Path | None = None,
        probe: Callable[[Path], VideoInfo] = probe_video,
        make_proxy: Callable[[VideoInfo], ProxyLink] | None = None,
        detect: Callable[[Path], list[Scene]] = detect_scenes,
        export: Callable[[str, Path, Path], str] | None = None,
        render: Callable[..., Path] = render_project,
        geocoder: Geocoder | None = None,
    ) -> None:
        super().__init__()
        self.setWindowTitle("videia")
        self.cache = ProxyCache(cache_dir or default_cache_dir())
        self._make_proxy = make_proxy or self.cache.generate
        self._detect = detect
        self._export = export or self._export_real
        self._render = render
        self._geocoder: Geocoder = geocoder or NominatimGeocoder()
        self.proxies: dict[Path, Path] = {}
        self.scenes: dict[Path, list[Scene]] = {}
        self.project_file: Path | None = None
        self._timeline: list[TimelineItem] = []  # plans de timeline conservés tels quels (US3-5)
        self.title_style: TitleStyle | None = None  # US7
        self.places: dict[Path, str] = {}  # US7 : lieu de chaque clip (par chemin d'original)
        self.music: Music | None = None  # US8
        self.mix = AudioMix()  # US12
        self.transition = Transition()  # US6 : appliquée entre tous les plans
        self._workers: list[Worker] = []

        self.import_panel = ImportPanel(probe=probe)
        self.setCentralWidget(self.import_panel)
        self.import_panel.videos_changed.connect(self._on_videos_changed)

        self.scenes_panel = ScenesPanel()
        dock = QDockWidget("Scènes", self)
        dock.setWidget(self.scenes_panel)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock)

        self.timeline_panel = TimelinePanel()
        self.timeline_view = self.timeline_panel.view
        self.timeline_panel.timeline_changed.connect(self._on_timeline_edited)
        self.timeline_panel.error.connect(self.statusBar().showMessage)
        timeline_dock = QDockWidget("Timeline", self)
        timeline_dock.setWidget(self.timeline_panel)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, timeline_dock)

        self.preview = PreviewPanel()
        preview_dock = QDockWidget("Aperçu", self)
        preview_dock.setWidget(self.preview)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, preview_dock)
        self._syncing_playhead = False
        self.timeline_view.playhead_changed.connect(self._on_playhead_clicked)
        self.preview.position_changed.connect(self._on_preview_position)

        self.progress = QProgressBar()
        self.progress.setMaximumWidth(220)
        self.progress.hide()
        self.statusBar().addPermanentWidget(self.progress)
        self._build_menus()

    # --- menus -------------------------------------------------------------------

    def _action(self, text: str, slot: Callable[[], None], shortcut: str = "") -> QAction:
        action = QAction(text, self)
        if shortcut:
            action.setShortcut(shortcut)
        action.triggered.connect(lambda _checked=False: slot())
        return action

    def _build_menus(self) -> None:
        file_menu = self.menuBar().addMenu("&Fichier")
        file_menu.addAction(self._action("&Ouvrir un projet…", self._choose_open, "Ctrl+O"))
        file_menu.addAction(self._action("&Enregistrer", self._save, "Ctrl+S"))
        file_menu.addAction(
            self._action("Enregistrer &sous…", self._choose_save_as, "Ctrl+Shift+S")
        )
        file_menu.addSeparator()
        file_menu.addAction(self._action("&Exporter…", self._choose_export, "Ctrl+E"))
        edit_menu = self.menuBar().addMenu("&Montage")
        edit_menu.addAction(self._action("Détecter les &scènes", self.detect_scenes))
        edit_menu.addAction(self._action("Créer les &proxies…", self._on_videos_changed))
        edit_menu.addAction(self._action("Créer la &timeline automatique", self.build_timeline))
        edit_menu.addAction(self._action("Garder les &meilleurs plans…", self._choose_best))
        edit_menu.addAction(self._action("&Transition…", self._choose_transition))
        edit_menu.addAction(self._action("T&itres lieu/date…", self._choose_titles))
        edit_menu.addAction(self._action("&Musique…", self._choose_music))
        edit_menu.addAction(self._action("Mi&xage audio…", self._choose_mix))
        edit_menu.addAction(
            self._action("Chercher les &lieux (Internet)…", self._confirm_find_places)
        )

    # --- erreurs / tâches --------------------------------------------------------

    def _show_error(self, message: str) -> None:
        QMessageBox.warning(self, "videia", message)

    def _start(
        self,
        kind: str,
        fn: Callable[[ProgressCallback], object],
        on_done: Callable[[object], None],
        busy: str,
    ) -> None:
        worker = Worker(fn)
        self._workers.append(worker)
        self.statusBar().showMessage(busy)
        worker.progress.connect(self._on_progress)

        def finish(error: str) -> None:
            self.progress.hide()
            self._workers.remove(worker)
            if error:
                self.statusBar().showMessage(f"Échec : {error}")
                self._show_error(error)
            self.task_done.emit(kind, error)
            worker.deleteLater()

        def done(result: object) -> None:
            on_done(result)
            finish("")

        worker.done.connect(done)
        worker.failed.connect(finish)
        worker.start()

    def _on_progress(self, current: int, total: int) -> None:
        self.progress.setRange(0, total)
        self.progress.setValue(current)
        self.progress.show()

    # --- US14 : proxies ----------------------------------------------------------

    def _ask_proxy(self, plan: ProxyPlan) -> bool:
        return ProxyOfferDialog(plan, self).exec() == ProxyOfferDialog.DialogCode.Accepted

    def _on_videos_changed(self) -> None:
        plan = plan_proxies(self.cache, self.import_panel.videos)
        for original, proxy in plan.existing.items():
            self._set_proxy(original, proxy)
        if not plan.todo or not self._ask_proxy(plan):
            return

        def run(progress: ProgressCallback) -> list[ProxyLink]:
            links = []
            for i, info in enumerate(plan.todo):
                progress(i, len(plan.todo))
                links.append(self._make_proxy(info))
            progress(len(plan.todo), len(plan.todo))
            return links

        def done(result: object) -> None:
            for link in result:  # type: ignore[attr-defined]
                self._set_proxy(link.original, link.proxy)
            self.statusBar().showMessage(f"{len(plan.todo)} proxy(s) créé(s)")

        self._start("proxy", run, done, "Création des proxies…")

    def _set_proxy(self, original: Path, proxy: Path) -> None:
        self.proxies[original] = proxy
        self.import_panel.set_proxy(original, True)

    # --- US2 : scènes ------------------------------------------------------------

    def detect_scenes(self) -> None:
        info = self.import_panel.selected_video()
        if info is None:
            self._show_error("Sélectionnez d'abord une vidéo dans la liste.")
            return
        source = self.proxies.get(info.path, info.path)

        def done(result: object) -> None:
            self.scenes[info.path] = result  # type: ignore[assignment]
            self.scenes_panel.show_scenes({p.name: s for p, s in self.scenes.items()})
            self.statusBar().showMessage(f"{len(self.scenes[info.path])} scène(s) détectée(s)")

        self._start("scenes", lambda _p: self._detect(source), done, "Détection des scènes…")

    # --- US3 : timeline automatique ----------------------------------------------

    def build_timeline(self) -> None:
        videos = self.import_panel.videos
        if not videos:
            self._show_error("Importez d'abord des vidéos.")
            return
        proxies, known = dict(self.proxies), dict(self.scenes)

        def run(progress: ProgressCallback) -> dict[Path, list[Scene]]:
            return detect_all(videos, proxies, known, self._detect, progress)

        def done(result: object) -> None:
            self.scenes = dict(result)  # type: ignore[call-overload]
            self.scenes_panel.show_scenes({p.name: s for p, s in self.scenes.items()})
            project = self._project("timeline")
            self._timeline = timeline_from_scenes(project, self.scenes)
            self.refresh_timeline()
            self.statusBar().showMessage(f"Timeline créée : {len(self._timeline)} plan(s)")

        self._start("timeline", run, done, "Analyse des scènes…")

    def refresh_timeline(self) -> None:
        project = self._project("timeline")
        self.timeline_panel.set_project(project)
        self.preview.set_project(project)

    def _on_playhead_clicked(self, seconds: float) -> None:
        if not self._syncing_playhead:
            self.preview.seek(seconds)

    def _on_preview_position(self, seconds: float) -> None:
        self._syncing_playhead = True
        try:
            self.timeline_view.set_playhead(seconds)
        finally:
            self._syncing_playhead = False

    def _on_timeline_edited(self) -> None:
        """US4 : la timeline éditée devient celle du projet (sauvegardée avec lui)."""
        self._timeline = self.timeline_panel.project.timeline
        self.preview.set_project(self.timeline_panel.project)

    # --- US10 : projet -----------------------------------------------------------

    def _project(self, name: str) -> Project:
        project = project_from_videos(name, self.import_panel.videos, self.proxies)
        project.timeline = self._timeline
        project.transition = self.transition
        project.titles = self.title_style
        project.music = self.music
        project.mix = self.mix
        for clip in project.clips:
            clip.place = self.places.get(clip.path)
        return project

    # --- US8 : musique ---------------------------------------------------------------

    def _download_track(self, track: MusicTrack) -> Music:
        return download_track(track, self.cache.directory.parent / "musique")

    def _choose_music(self) -> None:
        dialog = MusicDialog(
            self.music,
            self._download_track,
            make_generator=make_elevenlabs,
            parent=self,
            generate_dir=self.cache.directory.parent / "musique",
            suggestion=suggest_prompt(self._project("musique")),
        )
        dialog.exec()
        self.set_music(dialog.music)

    def _choose_mix(self) -> None:
        dialog = MixDialog(self.mix, self.music, self)
        if dialog.exec() == MixDialog.DialogCode.Accepted:
            self.set_mix(dialog.selected_mix(), dialog.selected_music_volume())

    def set_mix(self, mix: AudioMix, music_volume: float | None = None) -> None:
        self.mix = mix
        if self.music is not None and music_volume is not None:
            self.music.volume = music_volume
        self.statusBar().showMessage(
            f"Mixage : vidéos {mix.video_volume:g}" + (", ducking" if mix.ducking else "")
        )

    def set_music(self, music: Music | None) -> None:
        self.music = music
        self.statusBar().showMessage(f"Musique : {music.path.name}" if music else "Pas de musique")

    # --- US7 : titres lieu / date ------------------------------------------------

    def _choose_titles(self) -> None:
        dialog = TitlesDialog(self.title_style, self.import_panel.videos, self.places, self)
        if dialog.exec() == TitlesDialog.DialogCode.Accepted:
            self.set_titles(dialog.selected_style(), dialog.selected_places())

    def set_titles(self, style: TitleStyle | None, places: dict[Path, str]) -> None:
        self.title_style = style
        self.places = places
        self.statusBar().showMessage("Titres activés" if style else "Titres désactivés")

    def _places_to_find(self) -> list[VideoInfo]:
        return [
            v for v in self.import_panel.videos if v.lat is not None and v.path not in self.places
        ]

    def _confirm_find_places(self) -> None:
        todo = [
            v for v in self.import_panel.videos if v.lat is not None and v.path not in self.places
        ]
        if not todo:
            self._show_error("Aucun clip avec coordonnées GPS sans lieu.")
            return
        answer = QMessageBox.question(
            self,
            "videia",
            f"Les coordonnées GPS de {len(todo)} clip(s) vont être envoyées au service "
            "OpenStreetMap Nominatim pour trouver le nom du lieu. Continuer ?",
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.find_places()

    def find_places(self) -> None:
        """Géocodage inverse des clips géolocalisés (appelé seulement après accord explicite)."""
        todo = [
            v for v in self.import_panel.videos if v.lat is not None and v.path not in self.places
        ]
        geocoder = self._geocoder

        def run(progress: ProgressCallback) -> dict[Path, str]:
            found: dict[Path, str] = {}
            for i, v in enumerate(todo):
                progress(i, len(todo))
                if v.lat is not None and v.lon is not None:
                    name = geocoder.reverse(v.lat, v.lon)
                    if name:
                        found[v.path] = name
            progress(len(todo), len(todo))
            return found

        def done(result: object) -> None:
            found = dict(result)  # type: ignore[call-overload]
            self.places.update(found)
            self.statusBar().showMessage(f"{len(found)} lieu(x) trouvé(s) sur {len(todo)}")

        self._start("places", run, done, "Recherche des lieux…")

    # --- US11 : meilleurs plans ----------------------------------------------------

    def _choose_best(self) -> None:
        if not self._timeline:
            self._show_error("Créez d'abord la timeline.")
            return
        percent, ok = QInputDialog.getInt(
            self, "Meilleurs plans", "Garder quelle part de la durée (%) ?", 50, 5, 100
        )
        if ok:
            self.keep_best(percent / 100)

    def keep_best(self, ratio: float) -> None:
        """Garde les plans les plus nets et dynamiques jusqu'à `ratio` de la durée (annulable)."""
        project = self._project("timeline")

        def run(progress: ProgressCallback) -> list[TimelineItem]:
            return select_best(project.timeline, score_items(project, progress=progress), ratio)

        def done(result: object) -> None:
            kept = list(result)  # type: ignore[call-overload]
            removed = len(project.timeline) - len(kept)
            self.timeline_panel.replace_timeline(kept)
            self.statusBar().showMessage(f"{len(kept)} plan(s) gardé(s), {removed} retiré(s)")

        self._start("best", run, done, "Analyse de la netteté et du mouvement…")

    # --- US6 : transitions -------------------------------------------------------

    def set_transition(self, transition: Transition) -> None:
        self.transition = transition
        label = KINDS[transition.kind][0]
        suffix = f" ({transition.duration:g} s)" if transition.active else ""
        self.statusBar().showMessage(f"Transition : {label}{suffix}")

    def _choose_transition(self) -> None:
        dialog = TransitionDialog(self.transition, self)
        if dialog.exec() == TransitionDialog.DialogCode.Accepted:
            self.set_transition(dialog.selected())

    def save_project_to(self, file: Path) -> None:
        try:
            save_project(self._project(file.stem), file)
        except OSError as exc:
            self._show_error(f"Enregistrement impossible : {exc}")
            return
        self.project_file = file
        self.setWindowTitle(f"videia — {file.stem}")
        self.statusBar().showMessage(f"Projet enregistré : {file}")

    def open_project_from(self, file: Path) -> None:
        try:
            project = load_project(file)
        except ProjectError as exc:
            self._show_error(str(exc))
            return
        videos, proxies = videos_from_project(project)
        self.import_panel.set_videos(videos)
        self.proxies = {}
        self.scenes = {}
        self.scenes_panel.show_scenes({})
        self._timeline = project.timeline
        self.transition = project.transition
        self.title_style = project.titles
        self.music = project.music
        self.mix = project.mix
        self.places = {c.path: c.place for c in project.clips if c.place}
        self.refresh_timeline()
        for original, proxy in proxies.items():
            self._set_proxy(original, proxy)
        self.project_file = file
        self.setWindowTitle(f"videia — {project.name}")
        missing = [p for v in videos for p in (v.path, proxies.get(v.path)) if p and not p.exists()]
        msg = f"Projet ouvert : {project.name}"
        if missing:
            msg += f" — {len(missing)} fichier(s) introuvable(s)"
        self.statusBar().showMessage(msg)

    def _choose_open(self) -> None:
        name, _ = QFileDialog.getOpenFileName(self, "Ouvrir un projet", "", PROJECT_FILTER)
        if name:
            self.open_project_from(Path(name))

    def _choose_save_as(self) -> None:
        name, _ = QFileDialog.getSaveFileName(self, "Enregistrer le projet", "", PROJECT_FILTER)
        if name:
            file = Path(name)
            self.save_project_to(file if file.suffix else file.with_suffix(".json"))

    def _save(self) -> None:
        if self.project_file is None:
            self._choose_save_as()
        else:
            self.save_project_to(self.project_file)

    # --- US13 : export -----------------------------------------------------------

    @staticmethod
    def _export_real(profile_key: str, source: Path, output: Path) -> str:
        return export_file(get_profile(profile_key), source, output)

    def export_selected(self, profile_key: str, output: Path) -> None:
        info = self.import_panel.selected_video()
        if info is None:
            self._show_error("Sélectionnez d'abord une vidéo dans la liste.")
            return
        source = info.path  # toujours l'original, jamais le proxy

        def done(result: object) -> None:
            self.statusBar().showMessage(f"Export terminé ({result}) : {output}")

        self._start(
            "export", lambda _p: self._export(profile_key, source, output), done, "Export en cours…"
        )

    def export_timeline(self, profile_key: str, output: Path) -> None:
        """US5 : exporte la timeline (plans découpés dans les originaux)."""
        if not self._timeline:
            self._show_error("La timeline est vide.")
            return
        project = self._project(output.stem)

        def done(result: object) -> None:
            self.statusBar().showMessage(f"Export terminé : {result}")

        self._start(
            "export",
            lambda progress: self._render(project, profile_key, output, progress=progress),
            done,
            "Export de la timeline…",
        )

    def _choose_export(self) -> None:
        info = self.import_panel.selected_video()
        if self._timeline:
            label = f"la timeline ({len(self._timeline)} plan(s))"
        elif info is not None:
            label = info.path.name
        else:
            self._show_error("Créez une timeline ou sélectionnez une vidéo dans la liste.")
            return
        dialog = ExportDialog(label, self)
        if dialog.exec() != ExportDialog.DialogCode.Accepted:
            return
        key = dialog.selected_profile()
        name, _ = QFileDialog.getSaveFileName(self, "Exporter vers", "", "Vidéo MP4 (*.mp4)")
        if not name:
            return
        file = Path(name)
        file = file if file.suffix else file.with_suffix(".mp4")
        if self._timeline:
            self.export_timeline(key, file)
        else:
            self.export_selected(key, file)
