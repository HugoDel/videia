# SPDX-License-Identifier: GPL-3.0-or-later
"""US3 dans la fenêtre principale : timeline automatique depuis les scènes."""

from pathlib import Path

import pytest
from pytestqt.qtbot import QtBot

from videia.core.media import VideoInfo
from videia.core.project import TimelineItem
from videia.core.scenes import Scene
from videia.ui.main_window import MainWindow


def _info(path: Path) -> VideoInfo:
    return VideoInfo(path, "h264", 1920, 1080, 25.0, 10.0, True)


def _window(qtbot: QtBot, tmp_path: Path, detected: list[Path]) -> MainWindow:
    def detect(path: Path) -> list[Scene]:
        detected.append(path)
        return [Scene(0, 0.0, 4.0), Scene(1, 4.0, 10.0)]

    w = MainWindow(cache_dir=tmp_path / "cache", probe=_info, detect=detect)
    qtbot.addWidget(w)
    w._ask_proxy = lambda plan: False  # type: ignore[method-assign]
    w.errors = []  # type: ignore[attr-defined]
    w._show_error = w.errors.append  # type: ignore[method-assign,attr-defined]
    return w


def test_auto_timeline_places_one_item_per_scene(qtbot: QtBot, tmp_path: Path) -> None:
    media = tmp_path / "a.mp4"
    media.write_bytes(b"x")
    detected: list[Path] = []
    w = _window(qtbot, tmp_path, detected)
    w.import_panel.add_sources([media])
    with qtbot.waitSignal(w.task_done, timeout=5000) as sig:
        w.build_timeline()
    assert sig.args == ["timeline", ""]
    assert w._timeline == [TimelineItem(0, 0.0, 4.0), TimelineItem(0, 4.0, 10.0)]
    assert len(w.timeline_view.item_rects()) == 2
    assert detected == [media]


def test_auto_timeline_reuses_known_scenes_and_proxy(qtbot: QtBot, tmp_path: Path) -> None:
    a, b = tmp_path / "a.mp4", tmp_path / "b.mp4"
    a.write_bytes(b"x")
    b.write_bytes(b"x")
    detected: list[Path] = []
    w = _window(qtbot, tmp_path, detected)
    w.import_panel.add_sources([a, b])
    w.scenes[a] = [Scene(0, 0.0, 10.0)]
    w.proxies[b] = tmp_path / "b.proxy.mov"
    with qtbot.waitSignal(w.task_done, timeout=5000):
        w.build_timeline()
    assert detected == [tmp_path / "b.proxy.mov"]  # a déjà analysée, b sur son proxy
    assert [t.clip for t in w._timeline] == [0, 1, 1]


def test_auto_timeline_without_videos_reports_error(qtbot: QtBot, tmp_path: Path) -> None:
    w = _window(qtbot, tmp_path, [])
    w.build_timeline()
    assert w.errors == ["Importez d'abord des vidéos."]  # type: ignore[attr-defined]


def test_edits_in_panel_are_kept_in_the_project_and_saved(qtbot: QtBot, tmp_path: Path) -> None:
    from videia.core.project import load_project

    media = tmp_path / "a.mp4"
    media.write_bytes(b"x")
    w = _window(qtbot, tmp_path, [])
    w.import_panel.add_sources([media])
    with qtbot.waitSignal(w.task_done, timeout=5000):
        w.build_timeline()
    w.timeline_view.set_playhead(2.0)
    w.timeline_panel.cut_button.click()  # coupe le plan 0-4 en 0-2 et 2-4
    w.timeline_view.select(2)
    w.timeline_panel.delete_button.click()  # supprime le plan 4-10
    assert w._timeline == [TimelineItem(0, 0.0, 2.0), TimelineItem(0, 2.0, 4.0)]
    target = tmp_path / "p.json"
    w.save_project_to(target)
    assert load_project(target).timeline == w._timeline


def test_export_timeline_uses_render_with_profile_and_originals(
    qtbot: QtBot, tmp_path: Path
) -> None:
    from videia.core.project import Project

    media = tmp_path / "a.mp4"
    media.write_bytes(b"x")
    calls: list[tuple[Project, str, Path]] = []

    def fake_render(project: Project, profile: str, output: Path, progress: object = None) -> Path:
        calls.append((project, profile, output))
        return output

    w = _window(qtbot, tmp_path, [])
    w._render = fake_render
    w.import_panel.add_sources([media])
    w.proxies[media] = tmp_path / "a.proxy.mov"
    with qtbot.waitSignal(w.task_done, timeout=5000):
        w.build_timeline()
    out = tmp_path / "out.mp4"
    with qtbot.waitSignal(w.task_done, timeout=5000) as sig:
        w.export_timeline("whatsapp", out)
    assert sig.args == ["export", ""]
    project, profile, output = calls[0]
    assert (profile, output) == ("whatsapp", out)
    assert project.timeline == w._timeline
    assert project.clips[0].export_path == media  # l'original, pas le proxy


def test_export_empty_timeline_reports_error(qtbot: QtBot, tmp_path: Path) -> None:
    w = _window(qtbot, tmp_path, [])
    w.export_timeline("whatsapp", tmp_path / "o.mp4")
    assert w.errors == ["La timeline est vide."]  # type: ignore[attr-defined]


def test_export_failure_is_reported(qtbot: QtBot, tmp_path: Path) -> None:
    media = tmp_path / "a.mp4"
    media.write_bytes(b"x")
    w = _window(qtbot, tmp_path, [])

    def failing(project: object, profile: str, output: Path, progress: object = None) -> Path:
        raise RuntimeError("disque plein")

    w._render = failing  # type: ignore[assignment]
    w.import_panel.add_sources([media])
    with qtbot.waitSignal(w.task_done, timeout=5000):
        w.build_timeline()
    with qtbot.waitSignal(w.task_done, timeout=5000) as sig:
        w.export_timeline("whatsapp", tmp_path / "o.mp4")
    assert sig.args == ["export", "disque plein"]


def test_transition_is_set_saved_reloaded_and_passed_to_export(
    qtbot: QtBot, tmp_path: Path
) -> None:
    from videia.core.project import Project
    from videia.core.transitions import Transition

    media = tmp_path / "a.mp4"
    media.write_bytes(b"x")
    w = _window(qtbot, tmp_path, [])
    w.import_panel.add_sources([media])
    with qtbot.waitSignal(w.task_done, timeout=5000):
        w.build_timeline()
    w.set_transition(Transition("fade", 0.8))
    assert "Fondu enchaîné" in w.statusBar().currentMessage()
    w.save_project_to(tmp_path / "p.json")

    w2 = _window(qtbot, tmp_path, [])
    w2.open_project_from(tmp_path / "p.json")
    assert w2.transition == Transition("fade", 0.8)

    seen: list[Project] = []

    def fake_render(project: Project, key: str, out: Path, progress: object = None) -> Path:
        seen.append(project)
        return out

    w2._render = fake_render  # type: ignore[method-assign]
    with qtbot.waitSignal(w2.task_done, timeout=5000):
        w2.export_timeline("archivage-av1", tmp_path / "o.mp4")
    assert seen[0].transition == Transition("fade", 0.8)


def test_transition_dialog_returns_choice_and_disables_duration_for_none(qtbot: QtBot) -> None:
    from videia.core.transitions import Transition
    from videia.ui.transition_dialog import TransitionDialog

    d = TransitionDialog(Transition("none"))
    qtbot.addWidget(d)
    assert not d.duration.isEnabled()
    d.kinds.setCurrentIndex(d.kinds.findData("wipe"))
    d.duration.setValue(1.5)
    assert d.duration.isEnabled()
    assert d.selected() == Transition("wipe", 1.5)


def _geo_info(path: Path) -> VideoInfo:
    return VideoInfo(
        path, "h264", 1920, 1080, 25.0, 10.0, True, "2026-07-14T10:00:00Z", 45.76, 4.84
    )


def test_titles_dialog_roundtrip_and_places(qtbot: QtBot, tmp_path: Path) -> None:
    from videia.core.titles import TitleStyle
    from videia.ui.titles_dialog import TitlesDialog

    info = _geo_info(tmp_path / "a.mp4")
    d = TitlesDialog(None, [info], {})
    qtbot.addWidget(d)
    assert d.selected_style() is None and d.selected_places() == {}
    d.enabled.setChecked(True)
    d.position.setCurrentIndex(d.position.findData("top-right"))
    d.two_lines.setChecked(True)
    d.duration.setValue(4.0)
    d.table.item(0, 2).setText("  Lyon  ")  # type: ignore[union-attr]
    assert d.selected_style() == TitleStyle("top-right", True, 4.0)
    assert d.selected_places() == {info.path: "Lyon"}
    assert d.table.item(0, 1).text() == "14 juillet 2026"  # type: ignore[union-attr]


def test_titles_places_saved_reloaded_and_used_by_export(qtbot: QtBot, tmp_path: Path) -> None:
    from videia.core.project import Project
    from videia.core.titles import TitleStyle

    media = tmp_path / "a.mp4"
    media.write_bytes(b"x")
    w = MainWindow(cache_dir=tmp_path / "c", probe=_geo_info, detect=lambda p: [Scene(0, 0.0, 4.0)])
    qtbot.addWidget(w)
    w._ask_proxy = lambda plan: False  # type: ignore[method-assign]
    w.import_panel.add_sources([media])
    with qtbot.waitSignal(w.task_done, timeout=5000):
        w.build_timeline()
    w.set_titles(TitleStyle("bottom-center"), {media: "Lyon"})
    w.save_project_to(tmp_path / "p.json")

    w2 = MainWindow(cache_dir=tmp_path / "c", probe=_geo_info)
    qtbot.addWidget(w2)
    w2.open_project_from(tmp_path / "p.json")
    assert w2.title_style == TitleStyle("bottom-center") and w2.places == {media.resolve(): "Lyon"}
    seen: list[Project] = []
    w2._render = lambda project, key, out, progress=None: seen.append(project) or out  # type: ignore[method-assign,func-returns-value]
    with qtbot.waitSignal(w2.task_done, timeout=5000):
        w2.export_timeline("archivage-av1", tmp_path / "o.mp4")
    assert seen[0].titles == TitleStyle("bottom-center")
    assert seen[0].clips[0].place == "Lyon" and seen[0].clips[0].lat == 45.76


def test_find_places_only_calls_geocoder_when_asked_and_keeps_manual_places(
    qtbot: QtBot, tmp_path: Path
) -> None:
    calls: list[tuple[float, float]] = []

    class Fake:
        def reverse(self, lat: float, lon: float) -> str | None:
            calls.append((lat, lon))
            return "Lyon, France"

    a, b = tmp_path / "a.mp4", tmp_path / "b.mp4"
    a.write_bytes(b"x")
    b.write_bytes(b"x")
    w = MainWindow(cache_dir=tmp_path / "c", probe=_geo_info, geocoder=Fake())
    qtbot.addWidget(w)
    w._ask_proxy = lambda plan: False  # type: ignore[method-assign]
    w.import_panel.add_sources([a, b])
    assert calls == []  # aucun appel réseau à l'import
    w.places = {a.resolve(): "Chez moi"}
    with qtbot.waitSignal(w.task_done, timeout=5000):
        w.find_places()
    assert calls == [(45.76, 4.84)]  # seulement b
    assert w.places[a.resolve()] == "Chez moi" and w.places[b.resolve()] == "Lyon, France"


def test_music_dialog_search_download_volume_remove(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from videia.core.music import Music, MusicError, MusicTrack
    from videia.ui.music_dialog import MusicDialog

    tracks = [MusicTrack("1", "Calme", "Zoé", 125, "https://x/1.mp3", "https://cc/by", "Jamendo")]

    class Fake:
        def search(self, query: str, limit: int = 20) -> list[MusicTrack]:
            return tracks if query == "calme" else []

    def make(client_id: str) -> Fake:
        if not client_id:
            raise MusicError("identifiant d'API Jamendo manquant")
        return Fake()

    song = tmp_path / "s.mp3"
    song.write_bytes(b"x")
    d = MusicDialog(
        None, lambda t: Music(song, 0.35, t.title, t.artist, t.license_url, "Jamendo"), make
    )
    qtbot.addWidget(d)
    d.client_id.setText("")
    d.query.setText("calme")
    d.search()  # sans identifiant : message, pas de recherche
    assert "identifiant" in d.status.text() and d.results.count() == 0
    d.client_id.setText("cid")
    d.search()
    qtbot.waitUntil(lambda: d.results.count() == 1, timeout=5000)
    assert "Calme — Zoé (2:05)" == d.results.item(0).text()
    d.use_selected()  # rien de sélectionné
    d.results.setCurrentRow(0)
    d.volume.setValue(0.6)
    d.use_selected()
    qtbot.waitUntil(lambda: d.music is not None, timeout=5000)
    assert d.music is not None and d.music.volume == 0.6 and "Zoé" in d.status.text()
    d.volume.setValue(0.8)
    assert d.music.volume == 0.8
    d.remove()
    assert d.music is None and not d.remove_button.isEnabled()
    bad = tmp_path / "x.txt"
    bad.write_text("x")
    monkeypatch.setattr("videia.ui.music_dialog.QMessageBox.warning", lambda *a, **k: None)
    d.set_local_file(bad)
    assert d.music is None and "Erreur" in d.status.text()
    d.set_local_file(song)
    assert d.music is not None and d.music.path == song


def test_music_saved_reloaded_and_used_by_export(qtbot: QtBot, tmp_path: Path) -> None:
    from videia.core.music import Music
    from videia.core.project import Project

    media = tmp_path / "a.mp4"
    media.write_bytes(b"x")
    song = tmp_path / "s.mp3"
    song.write_bytes(b"x")
    w = _window(qtbot, tmp_path, [])
    w.import_panel.add_sources([media])
    with qtbot.waitSignal(w.task_done, timeout=5000):
        w.build_timeline()
    w.set_music(Music(song, 0.4, "T", "A", "https://cc", "Jamendo"))
    w.save_project_to(tmp_path / "p.json")
    w2 = _window(qtbot, tmp_path, [])
    w2.open_project_from(tmp_path / "p.json")
    assert w2.music == w.music
    seen: list[Project] = []
    w2._render = lambda project, key, out, progress=None: seen.append(project) or out  # type: ignore[method-assign,func-returns-value]
    with qtbot.waitSignal(w2.task_done, timeout=5000):
        w2.export_timeline("archivage-av1", tmp_path / "o.mp4")
    assert seen[0].music == w.music


def test_mix_dialog_and_window_roundtrip(qtbot: QtBot, tmp_path: Path) -> None:
    from videia.core.music import AudioMix, Music
    from videia.core.project import Project
    from videia.ui.mix_dialog import MixDialog

    d = MixDialog(AudioMix(), None)
    qtbot.addWidget(d)
    assert not d.music_volume.isEnabled() and not d.ducking.isEnabled()  # sans musique
    song = tmp_path / "s.mp3"
    song.write_bytes(b"x")
    d2 = MixDialog(AudioMix(0.5, True), Music(song, 0.2))
    qtbot.addWidget(d2)
    assert d2.selected_mix() == AudioMix(0.5, True) and d2.selected_music_volume() == 0.2
    d2.video_volume.setValue(0.0)
    d2.ducking.setChecked(False)
    assert d2.selected_mix() == AudioMix(0.0, False)

    media = tmp_path / "a.mp4"
    media.write_bytes(b"x")
    w = _window(qtbot, tmp_path, [])
    w.import_panel.add_sources([media])
    with qtbot.waitSignal(w.task_done, timeout=5000):
        w.build_timeline()
    w.set_music(Music(song, 0.2))
    w.set_mix(AudioMix(0.7, True), 0.45)
    assert w.music is not None and w.music.volume == 0.45
    w.save_project_to(tmp_path / "p.json")
    w2 = _window(qtbot, tmp_path, [])
    w2.open_project_from(tmp_path / "p.json")
    assert w2.mix == AudioMix(0.7, True) and w2.music == w.music
    seen: list[Project] = []
    w2._render = lambda project, key, out, progress=None: seen.append(project) or out  # type: ignore[method-assign,func-returns-value]
    with qtbot.waitSignal(w2.task_done, timeout=5000):
        w2.export_timeline("archivage-av1", tmp_path / "o.mp4")
    assert seen[0].mix == AudioMix(0.7, True)


def test_export_progress_reaches_the_progress_bar(qtbot: QtBot, tmp_path: Path) -> None:
    media = tmp_path / "a.mp4"
    media.write_bytes(b"x")
    w = _window(qtbot, tmp_path, [])
    steps: list[tuple[int, int]] = []

    def render(project: object, key: str, out: Path, progress: object = None) -> Path:
        for c in (0, 500, 1000):
            progress(c, 1000)  # type: ignore[operator]
        return out

    w._render = render
    w.progress.valueChanged.connect(lambda v: steps.append((v, w.progress.maximum())))
    w.import_panel.add_sources([media])
    with qtbot.waitSignal(w.task_done, timeout=5000):
        w.build_timeline()
    with qtbot.waitSignal(w.task_done, timeout=5000):
        w.export_timeline("whatsapp", tmp_path / "o.mp4")
    assert (500, 1000) in steps


def test_playhead_click_seeks_preview_and_preview_moves_playhead_without_loop(
    qtbot: QtBot, tmp_path: Path
) -> None:
    media = tmp_path / "a.mp4"
    media.write_bytes(b"x")
    w = _window(qtbot, tmp_path, [])
    w.import_panel.add_sources([media])
    with qtbot.waitSignal(w.task_done, timeout=5000):
        w.build_timeline()
    seeks: list[float] = []
    w.preview.controller.seek = seeks.append  # type: ignore[method-assign]
    w.timeline_view.set_playhead(5.0)  # clic sur la frise
    assert seeks == [5.0]
    w.preview.position_changed.emit(7.0)  # le lecteur avance
    assert w.timeline_view.playhead == 7.0
    assert seeks == [5.0]  # pas de rebond vers le lecteur
    assert w.preview.play_button.isEnabled()


def test_keep_best_runs_in_background_applies_and_is_undoable(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from videia.core.quality import PlanScore

    media = tmp_path / "a.mp4"
    media.write_bytes(b"x")
    w = _window(qtbot, tmp_path, [])
    w.import_panel.add_sources([media])
    with qtbot.waitSignal(w.task_done, timeout=5000):
        w.build_timeline()
    before = list(w._timeline)  # [0-4] et [4-10]
    assert len(before) == 2
    monkeypatch.setattr(
        "videia.ui.main_window.score_items",
        lambda project, progress=None: [PlanScore(0, 0, 0.2), PlanScore(0, 0, 0.9)],
    )
    with qtbot.waitSignal(w.task_done, timeout=5000) as sig:
        w.keep_best(0.6)  # 6 s sur 10 : le plan de 6 s
    assert sig.args == ["best", ""]
    assert w._timeline == [before[1]]
    assert "1 plan(s) gardé(s)" in w.statusBar().currentMessage()
    w.timeline_panel.undo()
    assert w._timeline == before


def test_keep_best_without_timeline_shows_error(qtbot: QtBot, tmp_path: Path) -> None:
    w = _window(qtbot, tmp_path, [])
    w._choose_best()
    assert w.errors and "timeline" in w.errors[0]  # type: ignore[attr-defined]


def test_music_dialog_generates_with_fake_service_and_reports_errors(
    qtbot: QtBot, tmp_path: Path
) -> None:
    from videia.core.music import MusicError
    from videia.core.music_ai import GeneratedAudio, GenerationRequest
    from videia.ui.music_dialog import MusicDialog

    class Service:
        name = "Faux"

        def generate(self, request: GenerationRequest, progress: object = None) -> GeneratedAudio:
            return GeneratedAudio(b"ID3x", ".mp3", "Titre IA")

    def make(key: str) -> Service:
        if not key:
            raise MusicError("clé d'API manquante")
        return Service()

    d = MusicDialog(
        None,
        lambda t: None,  # type: ignore[arg-type,return-value]
        make_generator=make,
        generate_dir=tmp_path / "ia",
        suggestion=GenerationRequest("Musique douce", 42.0),
    )
    qtbot.addWidget(d)
    assert d.ai_prompt.text() == "Musique douce"
    d.generate()  # pas de clé : erreur, aucun fichier
    assert "clé" in d.status.text() and d.music is None
    d.ai_key.setText("k")
    d.ai_prompt.setText("")
    d.generate()  # description vide
    assert "décrivez" in d.status.text() and d.music is None
    d.ai_prompt.setText("Piano calme")
    d.volume.setValue(0.5)
    d.generate()
    qtbot.waitUntil(lambda: d.music is not None, timeout=5000)
    assert d.music is not None and d.music.volume == 0.5 and "IA" in d.status.text()
    assert d.music.path.parent == tmp_path / "ia"
    assert d.ai_button.isEnabled()


def test_music_dialog_default_generator_is_not_configured(qtbot: QtBot, tmp_path: Path) -> None:
    from videia.ui.music_dialog import MusicDialog

    d = MusicDialog(None, lambda t: None, generate_dir=tmp_path)  # type: ignore[arg-type,return-value]
    qtbot.addWidget(d)
    d.ai_prompt.setText("calme")
    d.ai_key.setText("k")
    d.generate()
    assert "aucun service" in d.status.text()
