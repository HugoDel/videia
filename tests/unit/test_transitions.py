# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path

import pytest

from videia.core.export import PROFILES
from videia.core.project import Clip, Project, TimelineItem
from videia.core.render import build_render_command
from videia.core.transitions import Transition, TransitionError, output_duration, overlaps


def _tl(*durations: float) -> list[TimelineItem]:
    return [TimelineItem(0, 0.0, d) for d in durations]


def test_invalid_kind_or_duration_rejected() -> None:
    with pytest.raises(TransitionError):
        Transition("spirale")
    with pytest.raises(TransitionError):
        Transition("fade", 0)
    with pytest.raises(TransitionError):
        Transition("fade", 10)


def test_none_has_no_overlap() -> None:
    assert overlaps(_tl(2, 2, 2), Transition("none")) == [0.0, 0.0]
    assert output_duration(_tl(2, 2, 2), Transition("none")) == 6


def test_overlap_per_junction_and_total() -> None:
    t = Transition("fade", 0.5)
    assert overlaps(_tl(2, 2, 2), t) == [0.5, 0.5]
    assert output_duration(_tl(2, 2, 2), t) == pytest.approx(5.0)


def test_short_item_limits_overlap_to_half() -> None:
    assert overlaps(_tl(2, 0.6, 2), Transition("fade", 1.0)) == [0.3, 0.3]


def test_single_item_has_no_junction() -> None:
    assert overlaps(_tl(2), Transition("fade")) == []


def _project(kind: str) -> Project:
    clip = Clip(Path("a.mp4"), "h264", 320, 240, 25.0, 10.0, True)
    return Project("p", [clip], _tl(2, 2, 2), Transition(kind, 0.5))


def _graph(kind: str) -> str:
    cmd = build_render_command(_project(kind), PROFILES["archivage-av1"], "libsvtav1", Path("o"))
    return cmd[cmd.index("-filter_complex") + 1]


def test_graph_uses_xfade_and_acrossfade_with_cumulative_offsets() -> None:
    g = _graph("fade")
    assert "concat" not in g
    assert "[v0][v1]xfade=transition=fade:duration=0.500000:offset=1.500000[xv1]" in g
    assert "[xv1][v2]xfade=transition=fade:duration=0.500000:offset=3.000000[v]" in g
    assert "[a0][a1]acrossfade=d=0.500000[xa1]" in g and "[xa1][a2]acrossfade=d=0.500000[a]" in g


def test_none_keeps_concat() -> None:
    assert "concat=n=3:v=1:a=1" in _graph("none")
