# SPDX-License-Identifier: GPL-3.0-or-later
"""US1 de bout en bout : vrais fichiers générés par ffmpeg, vraie sonde, vrai panneau."""

import shutil
import subprocess
from pathlib import Path

import pytest
from pytestqt.qtbot import QtBot

from videia.ui.import_panel import ImportPanel

pytestmark = pytest.mark.skipif(
    shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
    reason="ffmpeg/ffprobe absents",
)


def _make(path: Path, vcodec: str | None, audio: bool = True) -> None:
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=d=1:s=320x240:r=25"]
    if audio:
        cmd += ["-f", "lavfi", "-i", "sine=d=1"]
    if vcodec:
        cmd += ["-c:v", vcodec]
    if vcodec == "libaom-av1":
        cmd += ["-cpu-used", "8"]
    subprocess.run([*cmd, "-shortest", str(path)], check=True)


def test_import_real_folder(qtbot: QtBot, tmp_path: Path) -> None:
    (tmp_path / "sub").mkdir()
    _make(tmp_path / "a.mp4", None)
    _make(tmp_path / "sub" / "b.mkv", "libaom-av1", audio=False)
    (tmp_path / "notes.txt").write_text("x")
    (tmp_path / "faux.mov").write_text("pas une vidéo")
    panel = ImportPanel()
    qtbot.addWidget(panel)
    panel.add_sources([tmp_path, tmp_path / "a.mp4"])
    rows = {
        panel.table.item(r, 0).text(): [panel.table.item(r, c).text() for c in range(1, 6)]
        for r in range(panel.table.rowCount())
    }
    assert set(rows) == {"a.mp4", "b.mkv"}
    assert rows["b.mkv"][0] == "av1"
    assert rows["b.mkv"][1] == "320x240"
    assert rows["b.mkv"][4] == "non"
    assert rows["a.mp4"][4] == "oui"
    assert len(panel.errors) == 1 and "faux.mov" in panel.errors[0]
