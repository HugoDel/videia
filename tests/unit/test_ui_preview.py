# SPDX-License-Identifier: GPL-3.0-or-later
"""Aperçu : logique de lecture avec un faux lecteur (lecture réelle : tests/integration)."""

from pathlib import Path

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtMultimedia import QMediaPlayer
from pytestqt.qtbot import QtBot

from videia.core.project import Clip, Project, TimelineItem
from videia.ui.preview_panel import PreviewController


class FakePlayer(QObject):
    positionChanged = Signal(int)  # noqa: N815
    mediaStatusChanged = Signal(object)  # noqa: N815
    errorOccurred = Signal(object, str)  # noqa: N815

    def __init__(self) -> None:
        super().__init__()
        self.calls: list[tuple[str, object]] = []

    def setSource(self, url: QUrl) -> None:  # noqa: N802
        self.calls.append(("source", url.toLocalFile()))

    def setPosition(self, ms: int) -> None:  # noqa: N802
        self.calls.append(("position", ms))

    def play(self) -> None:
        self.calls.append(("play", None))

    def pause(self) -> None:
        self.calls.append(("pause", None))

    def stop(self) -> None:
        self.calls.append(("stop", None))


def _project() -> Project:
    a = Clip(Path("a.mp4"), "h264", 320, 240, 25.0, 10.0, True, proxy_path=Path("a.proxy.mov"))
    b = Clip(Path("b.mp4"), "h264", 320, 240, 25.0, 10.0, True)
    tl = [TimelineItem(0, 1.0, 3.0), TimelineItem(0, 3.0, 4.0), TimelineItem(1, 0.0, 2.0)]
    return Project("p", [a, b], tl)


def _ctrl(qtbot: QtBot) -> tuple[PreviewController, FakePlayer]:
    player = FakePlayer()
    ctrl = PreviewController(player)
    ctrl.set_project(_project())
    return ctrl, player


def test_seek_loads_proxy_then_positions_once_loaded(qtbot: QtBot) -> None:
    ctrl, player = _ctrl(qtbot)
    ctrl.seek(1.5)
    assert player.calls == [("source", "a.proxy.mov")]  # le proxy, pas l'original
    player.mediaStatusChanged.emit(QMediaPlayer.MediaStatus.LoadedMedia)
    assert player.calls[-1] == ("position", 2500)  # 1,0 + 1,5
    ctrl.seek(1.8)  # même plan : pas de rechargement
    assert (
        player.calls[-1] == ("position", 2800) and sum(c[0] == "source" for c in player.calls) == 1
    )


def test_seek_outside_timeline_is_ignored(qtbot: QtBot) -> None:
    ctrl, player = _ctrl(qtbot)
    ctrl.seek(99)
    assert player.calls == []


def test_play_pause_toggle_and_empty_timeline(qtbot: QtBot) -> None:
    ctrl, player = _ctrl(qtbot)
    states: list[bool] = []
    ctrl.state_changed.connect(states.append)
    ctrl.toggle()
    assert ctrl.playing and ("play", None) in player.calls and states == [True]
    ctrl.toggle()
    assert not ctrl.playing and states == [True, False]
    empty = PreviewController(FakePlayer())
    empty.play()
    assert not empty.playing


def test_position_is_reported_on_timeline_time(qtbot: QtBot) -> None:
    ctrl, player = _ctrl(qtbot)
    ctrl.play()
    player.mediaStatusChanged.emit(QMediaPlayer.MediaStatus.LoadedMedia)
    got: list[float] = []
    ctrl.position_changed.connect(got.append)
    player.positionChanged.emit(1500)  # plan 0 commence à 1,0 s source
    assert got == [0.5]


def test_end_of_item_jumps_to_next_non_contiguous_item_then_stops_at_the_end(
    qtbot: QtBot,
) -> None:
    ctrl, player = _ctrl(qtbot)
    ctrl.play()
    player.mediaStatusChanged.emit(QMediaPlayer.MediaStatus.LoadedMedia)
    player.positionChanged.emit(3000)  # fin du plan 0 : le plan 1 est contigu (même clip)
    assert ctrl.current_index == 1 and sum(c[0] == "source" for c in player.calls) == 1
    player.positionChanged.emit(4000)  # fin du plan 1 : le plan 2 est un autre clip
    assert ctrl.current_index == 2 and player.calls[-2] == ("source", "b.mp4")
    player.mediaStatusChanged.emit(QMediaPlayer.MediaStatus.LoadedMedia)
    assert player.calls[-1] == ("position", 0)
    player.positionChanged.emit(2000)  # fin du dernier plan
    assert not ctrl.playing and ctrl.current_index == -1


def test_errors_are_forwarded(qtbot: QtBot) -> None:
    ctrl, player = _ctrl(qtbot)
    errors: list[str] = []
    ctrl.error.connect(errors.append)
    player.errorOccurred.emit(1, "codec inconnu")
    assert errors == ["codec inconnu"]


def test_shortened_timeline_stops_stale_playback(qtbot: QtBot) -> None:
    ctrl, player = _ctrl(qtbot)
    ctrl.seek(4.5)
    assert ctrl.current_index == 2
    p = _project()
    p.timeline = p.timeline[:1]
    ctrl.set_project(p)
    assert ctrl.current_index == -1 and ("stop", None) in player.calls
