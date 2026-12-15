# SPDX-License-Identifier: GPL-3.0-or-later
"""UI : proxy à l'import (US14), scènes (US2), projet (US10), export (US13)."""

from pathlib import Path

import pytest
from pytestqt.qtbot import QtBot

from videia.core.export import DEFAULT_PROFILE, NoEncoderError
from videia.core.media import VideoInfo
from videia.core.project import load_project
from videia.core.proxy import ProxyCache, ProxyLink, ProxyPlan
from videia.core.scenes import Scene
from videia.ui.export_dialog import ExportDialog
from videia.ui.main_window import MainWindow
from videia.ui.proxy_dialog import ProxyOfferDialog


def _info(path: Path, duration: float = 10.0) -> VideoInfo:
    return VideoInfo(path, "hevc", 3840, 2160, 30.0, duration, True)


def _window(qtbot: QtBot, tmp_path: Path, **kw: object) -> MainWindow:
    w = MainWindow(cache_dir=tmp_path / "cache", probe=_info, **kw)  # type: ignore[arg-type]
    qtbot.addWidget(w)
    w.errors = []  # type: ignore[attr-defined]
    w._show_error = w.errors.append  # type: ignore[method-assign,attr-defined]
    return w


def _media(tmp_path: Path, name: str = "a.mp4") -> Path:
    p = tmp_path / name
    p.write_bytes(b"x")
    return p


# --- US14 : proposition de proxy -------------------------------------------------


def test_proxy_dialog_shows_required_space_and_can_be_refused(qtbot: QtBot) -> None:
    plan = ProxyPlan([_info(Path("a.mp4"))], {}, 5 * 1024**3, 100 * 1024**3)
    d = ProxyOfferDialog(plan)
    qtbot.addWidget(d)
    assert "5.0 Go" in d.message.text()
    assert "100.0 Go" in d.message.text()
    assert d.accept_button.isEnabled()
    assert d.warning.isHidden()


def test_proxy_dialog_blocks_when_disk_too_small(qtbot: QtBot) -> None:
    plan = ProxyPlan([_info(Path("a.mp4"))], {}, 5 * 1024**3, 1024**3)
    d = ProxyOfferDialog(plan)
    qtbot.addWidget(d)
    d.show()
    assert not d.accept_button.isEnabled()
    assert d.warning.isVisible()


def test_import_offers_proxy_and_accepting_generates_it(qtbot: QtBot, tmp_path: Path) -> None:
    media = _media(tmp_path)
    offers: list[ProxyPlan] = []

    def make(info: VideoInfo) -> ProxyLink:
        proxy = tmp_path / "cache" / "a.mov"
        proxy.parent.mkdir(exist_ok=True)
        proxy.write_bytes(b"p")
        return ProxyLink(info.path, proxy)

    w = _window(qtbot, tmp_path, make_proxy=make)
    w._ask_proxy = lambda plan: offers.append(plan) or True  # type: ignore[method-assign,func-returns-value]
    with qtbot.waitSignal(w.task_done, timeout=5000) as sig:
        w.import_panel.add_sources([media])
    assert sig.args == ["proxy", ""]
    assert len(offers) == 1
    assert w.proxies == {media: tmp_path / "cache" / "a.mov"}
    assert w.import_panel.table.item(0, 6).text() == "oui"


def test_refusing_proxy_keeps_originals(qtbot: QtBot, tmp_path: Path) -> None:
    media = _media(tmp_path)
    w = _window(qtbot, tmp_path, make_proxy=lambda i: pytest.fail("ne doit pas générer"))
    w._ask_proxy = lambda plan: False  # type: ignore[method-assign]
    w.import_panel.add_sources([media])
    assert w.proxies == {}
    assert w.import_panel.table.item(0, 6).text() == "non"


def test_existing_proxy_is_reused_without_offer(qtbot: QtBot, tmp_path: Path) -> None:
    media = _media(tmp_path)
    cache = ProxyCache(tmp_path / "cache")
    cache.directory.mkdir()
    cache.proxy_path(media).write_bytes(b"p")
    w = _window(qtbot, tmp_path, make_proxy=lambda i: pytest.fail("régénéré"))
    w._ask_proxy = lambda plan: pytest.fail("proposition inutile")  # type: ignore[method-assign]
    w.import_panel.add_sources([media])
    assert w.proxies == {media: cache.proxy_path(media)}
    assert w.import_panel.table.item(0, 6).text() == "oui"


def test_proxy_failure_is_reported(qtbot: QtBot, tmp_path: Path) -> None:
    media = _media(tmp_path)

    def boom(info: VideoInfo) -> ProxyLink:
        raise RuntimeError("disque plein")

    w = _window(qtbot, tmp_path, make_proxy=boom)
    w._ask_proxy = lambda plan: True  # type: ignore[method-assign]
    with qtbot.waitSignal(w.task_done, timeout=5000) as sig:
        w.import_panel.add_sources([media])
    assert sig.args == ["proxy", "disque plein"]
    assert w.errors and "disque plein" in w.errors[0]  # type: ignore[attr-defined]


# --- US2 : scènes ----------------------------------------------------------------


def test_detect_scenes_lists_them_for_selected_clip(qtbot: QtBot, tmp_path: Path) -> None:
    media = _media(tmp_path)
    scenes = [Scene(0, 0.0, 4.0), Scene(1, 4.0, 10.0)]
    w = _window(qtbot, tmp_path, detect=lambda path: scenes)
    w._ask_proxy = lambda plan: False  # type: ignore[method-assign]
    w.import_panel.add_sources([media])
    w.import_panel.table.selectRow(0)
    with qtbot.waitSignal(w.task_done, timeout=5000) as sig:
        w.detect_scenes()
    assert sig.args == ["scenes", ""]
    table = w.scenes_panel.table
    assert table.rowCount() == 2
    assert [table.item(1, c).text() for c in range(5)] == ["a.mp4", "2", "00:04", "00:10", "6.0 s"]


def test_detect_scenes_without_clip_reports(qtbot: QtBot, tmp_path: Path) -> None:
    w = _window(qtbot, tmp_path)
    w.detect_scenes()
    assert w.errors  # type: ignore[attr-defined]


# --- US10 : projet ---------------------------------------------------------------


def test_save_then_open_restores_clips_and_proxy(qtbot: QtBot, tmp_path: Path) -> None:
    media = _media(tmp_path)
    proxy = tmp_path / "a.mov"
    w = _window(qtbot, tmp_path)
    w._ask_proxy = lambda plan: False  # type: ignore[method-assign]
    w.import_panel.add_sources([media])
    w.proxies[media] = proxy
    file = tmp_path / "mon-projet.json"
    w.save_project_to(file)
    assert load_project(file).clips[0].proxy_path == proxy.resolve()

    w2 = _window(qtbot, tmp_path)
    w2.open_project_from(file)
    assert w2.import_panel.videos == [_info(media.resolve())]
    assert w2.proxies == {media.resolve(): proxy.resolve()}
    assert w2.import_panel.table.item(0, 6).text() == "oui"
    assert "mon-projet" in w2.windowTitle()


def test_open_invalid_project_shows_error_and_keeps_state(qtbot: QtBot, tmp_path: Path) -> None:
    media = _media(tmp_path)
    bad = tmp_path / "bad.json"
    bad.write_text("pas du json")
    w = _window(qtbot, tmp_path)
    w._ask_proxy = lambda plan: False  # type: ignore[method-assign]
    w.import_panel.add_sources([media])
    w.open_project_from(bad)
    assert w.errors  # type: ignore[attr-defined]
    assert len(w.import_panel.videos) == 1


def test_open_warns_about_missing_media(qtbot: QtBot, tmp_path: Path) -> None:
    media = _media(tmp_path)
    w = _window(qtbot, tmp_path)
    w._ask_proxy = lambda plan: False  # type: ignore[method-assign]
    w.import_panel.add_sources([media])
    file = tmp_path / "p.json"
    w.save_project_to(file)
    media.unlink()
    w2 = _window(qtbot, tmp_path)
    w2.open_project_from(file)
    assert "introuvable" in w2.statusBar().currentMessage()


# --- US13 : export ---------------------------------------------------------------


def test_export_dialog_defaults_to_av1(qtbot: QtBot) -> None:
    d = ExportDialog("a.mp4")
    qtbot.addWidget(d)
    assert d.selected_profile() == DEFAULT_PROFILE
    assert d.profiles.count() >= 4


def test_export_uses_original_not_proxy(qtbot: QtBot, tmp_path: Path) -> None:
    media = _media(tmp_path)
    used: list[tuple[str, Path, Path]] = []
    w = _window(qtbot, tmp_path, export=lambda key, src, out: used.append((key, src, out)) or "x")
    w._ask_proxy = lambda plan: False  # type: ignore[method-assign]
    w.import_panel.add_sources([media])
    w.proxies[media] = tmp_path / "a.mov"
    w.import_panel.table.selectRow(0)
    out = tmp_path / "out.mp4"
    with qtbot.waitSignal(w.task_done, timeout=5000) as sig:
        w.export_selected("whatsapp", out)
    assert sig.args == ["export", ""]
    assert used == [("whatsapp", media, out)]


def test_export_without_encoder_reports(qtbot: QtBot, tmp_path: Path) -> None:
    media = _media(tmp_path)

    def none(key: str, src: Path, out: Path) -> str:
        raise NoEncoderError("aucun encodeur h264 utilisable")

    w = _window(qtbot, tmp_path, export=none)
    w._ask_proxy = lambda plan: False  # type: ignore[method-assign]
    w.import_panel.add_sources([media])
    w.import_panel.table.selectRow(0)
    with qtbot.waitSignal(w.task_done, timeout=5000):
        w.export_selected("whatsapp", tmp_path / "o.mp4")
    assert "aucun encodeur" in w.errors[0]  # type: ignore[attr-defined]
