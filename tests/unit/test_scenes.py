# SPDX-License-Identifier: GPL-3.0-or-later
import pytest

from videia.core.scenes import Scene, build_scenes, parse_showinfo


def test_parse_showinfo_extracts_cut_times() -> None:
    stderr = (
        "[Parsed_showinfo_1 @ 0x1] n:   0 pts:  300 pts_time:3 pos: 1 fmt:yuv420p\n"
        "bruit\n"
        "[Parsed_showinfo_1 @ 0x1] n:   1 pts: 7500 pts_time:7.5 pos: 2 fmt:yuv420p\n"
    )
    assert parse_showinfo(stderr) == [3.0, 7.5]


def test_build_scenes_covers_whole_duration() -> None:
    assert build_scenes([3.0, 7.5], 10.0) == [
        Scene(0, 0.0, 3.0),
        Scene(1, 3.0, 7.5),
        Scene(2, 7.5, 10.0),
    ]


def test_build_scenes_without_cut_gives_single_scene() -> None:
    assert build_scenes([], 5.0) == [Scene(0, 0.0, 5.0)]


def test_build_scenes_drops_cuts_too_close_or_out_of_range() -> None:
    scenes = build_scenes([0.2, 3.0, 3.3, 10.0, 12.0], 10.0, min_duration=1.0)
    assert [(s.start, s.end) for s in scenes] == [(0.0, 3.0), (3.0, 10.0)]


def test_scene_duration() -> None:
    assert Scene(0, 1.0, 3.5).duration == pytest.approx(2.5)
