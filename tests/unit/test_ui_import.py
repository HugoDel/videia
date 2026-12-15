# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path

from pytestqt.qtbot import QtBot

from videia.core.media import MediaProbeError, VideoInfo
from videia.ui.import_panel import ImportPanel


def _info(path: Path) -> VideoInfo:
    return VideoInfo(path, "av1", 1920, 1080, 30.0, 65.5, True)


def _fake_probe(path: Path) -> VideoInfo:
    if path.name == "bad.mp4":
        raise MediaProbeError(f"aucun flux vidéo dans {path}")
    return _info(path)


def _panel(qtbot: QtBot) -> ImportPanel:
    panel = ImportPanel(probe=_fake_probe)
    qtbot.addWidget(panel)
    return panel


def test_import_folder_keeps_only_videos_without_duplicates(qtbot: QtBot, tmp_path: Path) -> None:
    (tmp_path / "sub").mkdir()
    (tmp_path / "a.mp4").touch()
    (tmp_path / "sub" / "b.MKV").touch()
    (tmp_path / "notes.txt").touch()
    panel = _panel(qtbot)
    panel.add_sources([tmp_path, tmp_path / "a.mp4"])
    assert panel.table.rowCount() == 2


def test_row_shows_metadata(qtbot: QtBot, tmp_path: Path) -> None:
    (tmp_path / "a.mp4").touch()
    panel = _panel(qtbot)
    panel.add_sources([tmp_path])
    texts = [panel.table.item(0, c).text() for c in range(panel.table.columnCount())]
    assert texts == ["a.mp4", "av1", "1920x1080", "30.0", "01:06", "oui", "non"]


def test_reimport_does_not_duplicate(qtbot: QtBot, tmp_path: Path) -> None:
    (tmp_path / "a.mp4").touch()
    panel = _panel(qtbot)
    panel.add_sources([tmp_path])
    panel.add_sources([tmp_path])
    assert panel.table.rowCount() == 1


def test_unreadable_file_reports_error_and_is_not_listed(qtbot: QtBot, tmp_path: Path) -> None:
    (tmp_path / "bad.mp4").touch()
    (tmp_path / "ok.mp4").touch()
    panel = _panel(qtbot)
    panel.add_sources([tmp_path])
    assert panel.table.rowCount() == 1
    assert len(panel.errors) == 1
    assert "bad.mp4" in panel.errors[0]


def test_videos_property_and_signal(qtbot: QtBot, tmp_path: Path) -> None:
    (tmp_path / "a.mp4").touch()
    panel = _panel(qtbot)
    with qtbot.waitSignal(panel.videos_changed):
        panel.add_sources([tmp_path])
    assert [v.path.name for v in panel.videos] == ["a.mp4"]


def test_buttons_use_file_dialogs(qtbot: QtBot, tmp_path: Path, monkeypatch) -> None:
    from PySide6.QtWidgets import QFileDialog

    (tmp_path / "a.mp4").touch()
    (tmp_path / "d").mkdir()
    (tmp_path / "d" / "b.mov").touch()
    monkeypatch.setattr(
        QFileDialog, "getOpenFileNames", lambda *a, **k: ([str(tmp_path / "a.mp4")], "")
    )
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *a, **k: str(tmp_path / "d"))
    panel = _panel(qtbot)
    panel.add_files_button.click()
    assert [v.path.name for v in panel.videos] == ["a.mp4"]
    panel.add_folder_button.click()
    assert [v.path.name for v in panel.videos] == ["a.mp4", "b.mov"]


def test_cancelled_dialogs_add_nothing(qtbot: QtBot, monkeypatch) -> None:
    from PySide6.QtWidgets import QFileDialog

    monkeypatch.setattr(QFileDialog, "getOpenFileNames", lambda *a, **k: ([], ""))
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *a, **k: "")
    panel = _panel(qtbot)
    panel.add_files_button.click()
    panel.add_folder_button.click()
    assert panel.table.rowCount() == 0


def test_drop_event_imports_dropped_paths(qtbot: QtBot, tmp_path: Path) -> None:
    from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
    from PySide6.QtGui import QDropEvent

    (tmp_path / "a.mp4").touch()
    (tmp_path / "x.txt").touch()
    panel = _panel(qtbot)
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(tmp_path))])
    event = QDropEvent(
        QPointF(5, 5),
        Qt.DropAction.CopyAction,
        mime,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    panel.dropEvent(event)
    assert [v.path.name for v in panel.videos] == ["a.mp4"]


def test_status_reports_count_and_errors(qtbot: QtBot, tmp_path: Path) -> None:
    (tmp_path / "bad.mp4").touch()
    (tmp_path / "ok.mp4").touch()
    panel = _panel(qtbot)
    panel.add_sources([tmp_path])
    text = panel.status.text()
    assert "1 vidéo(s)" in text
    assert "1 erreur(s)" in text
    assert "bad.mp4" in text


def test_no_signal_when_nothing_added(qtbot: QtBot, tmp_path: Path) -> None:
    (tmp_path / "bad.mp4").touch()
    panel = _panel(qtbot)
    with qtbot.assertNotEmitted(panel.videos_changed):
        panel.add_sources([tmp_path])
        panel.add_sources([tmp_path / "inexistant"])
