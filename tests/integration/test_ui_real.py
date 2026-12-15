# SPDX-License-Identifier: GPL-3.0-or-later
"""UI branchée sur ffmpeg réel : import -> proxy -> scènes -> projet -> réouverture -> export."""

from pathlib import Path

from pytestqt.qtbot import QtBot

from tests.media_factory import make_three_scene_video, requires_ffmpeg
from videia.core.export import DEFAULT_PROFILE, PROFILES
from videia.core.media import probe_video
from videia.ui.main_window import MainWindow

pytestmark = requires_ffmpeg


def test_full_ui_flow(qtbot: QtBot, tmp_path: Path) -> None:
    media = make_three_scene_video(tmp_path / "voyage.mp4", size="1280x720", fps=25, seconds=2)
    w = MainWindow(cache_dir=tmp_path / "cache")
    qtbot.addWidget(w)
    errors: list[str] = []
    w._show_error = errors.append  # type: ignore[method-assign]
    w._ask_proxy = lambda plan: True  # type: ignore[method-assign]

    with qtbot.waitSignal(w.task_done, timeout=120_000) as sig:
        w.import_panel.add_sources([tmp_path])
    assert sig.args == ["proxy", ""]
    proxy = w.proxies[media]
    assert probe_video(proxy).height == 720
    assert w.import_panel.table.item(0, 6).text() == "oui"

    w.import_panel.table.selectRow(0)
    with qtbot.waitSignal(w.task_done, timeout=120_000) as sig:
        w.detect_scenes()
    assert sig.args == ["scenes", ""]
    assert w.scenes_panel.table.rowCount() == 3

    project_file = tmp_path / "p.json"
    w.save_project_to(project_file)
    w2 = MainWindow(cache_dir=tmp_path / "cache")
    qtbot.addWidget(w2)
    w2._show_error = errors.append  # type: ignore[method-assign]
    w2.open_project_from(project_file)
    assert w2.proxies == {media.resolve(): proxy.resolve()}

    w2.import_panel.table.selectRow(0)
    profile = DEFAULT_PROFILE  # AV1 par défaut
    out = tmp_path / "out.mp4"
    with qtbot.waitSignal(w2.task_done, timeout=300_000) as sig:
        w2.export_selected(profile, out)
    assert sig.args == ["export", ""]
    assert probe_video(out).height <= PROFILES[profile].max_height
    assert not errors
