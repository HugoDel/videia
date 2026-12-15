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
    assert texts == ["a.mp4", "av1", "1920x1080", "30.0", "01:06", "oui"]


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
