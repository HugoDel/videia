# SPDX-License-Identifier: GPL-3.0-or-later
"""Aperçu : décodage et lecture réels (QtMultimedia + vrais fichiers ffmpeg, original et proxy)."""

from pathlib import Path

from pytestqt.qtbot import QtBot

from tests.media_factory import make_clip, requires_ffmpeg
from videia.core.media import probe_video
from videia.core.project import Clip, Project, TimelineItem
from videia.core.proxy import ProxyCache
from videia.ui.preview_panel import PreviewPanel

pytestmark = requires_ffmpeg


def _project(tmp_path: Path, with_proxy: bool) -> Project:
    video = make_clip(tmp_path / "v.mp4", "testsrc2=d=3:s=320x240:r=25", vcodec="mpeg4")
    info = probe_video(video)
    proxy = ProxyCache(tmp_path / "proxies").generate(info).proxy if with_proxy else None
    clip = Clip(video, info.codec, 320, 240, 25.0, info.duration, True, proxy_path=proxy)
    return Project("p", [clip], [TimelineItem(0, 0.5, 1.5), TimelineItem(0, 2.0, 3.0)])


def _play_and_check(qtbot: QtBot, project: Project) -> None:
    panel = PreviewPanel()
    qtbot.addWidget(panel)
    errors: list[str] = []
    panel.controller.error.connect(errors.append)
    positions: list[float] = []
    panel.position_changed.connect(positions.append)
    panel.set_project(project)
    panel.seek(0.2)
    panel.controller.play()
    qtbot.waitUntil(lambda: errors or any(p > 0.5 for p in positions), timeout=20000)
    assert errors == [], errors
    assert panel.play_button.text().startswith("⏸")
    # le plan 0 se termine, la lecture passe au plan 1 (saut 1,5 s -> 2,0 s du clip source)
    qtbot.waitUntil(lambda: errors or panel.controller.current_index == 1, timeout=20000)
    assert errors == [], errors
    qtbot.waitUntil(lambda: any(p > 1.2 for p in positions), timeout=20000)
    panel.controller.pause()


def test_preview_plays_original_and_jumps_to_next_item(qtbot: QtBot, tmp_path: Path) -> None:
    _play_and_check(qtbot, _project(tmp_path, with_proxy=False))


def test_preview_plays_the_dnxhr_proxy(qtbot: QtBot, tmp_path: Path) -> None:
    project = _project(tmp_path, with_proxy=True)
    assert project.clips[0].edit_path.suffix == ".mov"
    _play_and_check(qtbot, project)
