# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path

import pytest

from videia.core.project import Clip, TimelineItem
from videia.core.scenes import Scene
from videia.core.timeline import auto_timeline, item_duration, offsets, total_duration


def _clip(duration: float) -> Clip:
    return Clip(Path("a.mp4"), "h264", 1920, 1080, 25.0, duration, True)


def test_one_item_per_scene_in_clip_then_scene_order() -> None:
    clips = [_clip(6.0), _clip(4.0)]
    scenes = {
        1: [Scene(0, 0.0, 1.5), Scene(1, 1.5, 4.0)],
        0: [Scene(0, 0.0, 2.0), Scene(1, 2.0, 6.0)],
    }
    assert auto_timeline(clips, scenes) == [
        TimelineItem(0, 0.0, 2.0),
        TimelineItem(0, 2.0, 6.0),
        TimelineItem(1, 0.0, 1.5),
        TimelineItem(1, 1.5, 4.0),
    ]


def test_clip_without_scenes_becomes_a_single_item() -> None:
    assert auto_timeline([_clip(3.0)], {}) == [TimelineItem(0, 0.0, 3.0)]


def test_scene_end_is_clamped_to_clip_duration() -> None:
    items = auto_timeline([_clip(4.0)], {0: [Scene(0, 0.0, 4.02)]})
    assert items == [TimelineItem(0, 0.0, 4.0)]


def test_degenerate_scenes_are_dropped() -> None:
    items = auto_timeline([_clip(4.0)], {0: [Scene(0, 0.0, 4.0), Scene(1, 4.0, 4.02)]})
    assert items == [TimelineItem(0, 0.0, 4.0)]


def test_offsets_and_total_duration() -> None:
    tl = [TimelineItem(0, 0.0, 2.0), TimelineItem(0, 5.0, 6.5), TimelineItem(1, 1.0, 3.0)]
    assert [item_duration(t) for t in tl] == [2.0, 1.5, 2.0]
    assert offsets(tl) == [0.0, 2.0, 3.5]
    assert total_duration(tl) == pytest.approx(5.5)
    assert offsets([]) == [] and total_duration([]) == 0.0


def test_locate_maps_timeline_time_to_item_and_source_time() -> None:
    from videia.core.timeline import locate

    tl = [TimelineItem(0, 1.0, 3.0), TimelineItem(1, 0.0, 2.0), TimelineItem(0, 5.0, 6.0)]
    assert locate(tl, 0.0) == (0, 1.0)
    assert locate(tl, 1.5) == (0, 2.5)
    assert locate(tl, 2.0) == (1, 0.0)  # la jonction appartient au plan suivant
    assert locate(tl, 3.5) == (1, 1.5)
    assert locate(tl, 5.0) == (2, 6.0)  # fin exacte = fin du dernier plan
    assert locate(tl, 5.1) is None and locate(tl, -0.1) is None and locate([], 0) is None
