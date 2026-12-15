# SPDX-License-Identifier: GPL-3.0-or-later
import pytest

from videia.core.project import TimelineItem
from videia.core.timeline import (
    TimelineError,
    delete_item,
    move_item,
    offsets,
    split_at,
    total_duration,
)

A = TimelineItem(0, 0.0, 2.0)
B = TimelineItem(0, 5.0, 8.0)
C = TimelineItem(1, 1.0, 2.5)


def test_split_inside_second_item_uses_timeline_position() -> None:
    result = split_at([A, B, C], 3.0)  # B commence à 2 s -> coupe à 1 s dans B
    assert result == [A, TimelineItem(0, 5.0, 6.0), TimelineItem(0, 6.0, 8.0), C]
    assert total_duration(result) == total_duration([A, B, C])


def test_split_does_not_modify_input() -> None:
    tl = [A, B]
    split_at(tl, 1.0)
    assert tl == [A, B]


@pytest.mark.parametrize("position", [0.0, 2.0, 5.0, 6.0, -1.0, 99.0, 0.01, 1.99])
def test_split_on_junction_outside_or_too_close_to_edge_fails(position: float) -> None:
    with pytest.raises(TimelineError):
        split_at([A, B, C][:2], position)


def test_split_empty_timeline_fails() -> None:
    with pytest.raises(TimelineError):
        split_at([], 1.0)


def test_move_changes_order_and_recomputes_offsets() -> None:
    result = move_item([A, B, C], 2, 0)
    assert result == [C, A, B]
    assert offsets(result) == [0.0, 1.5, 3.5]
    assert move_item([A, B, C], 0, 1) == [B, A, C]


def test_move_to_same_place_is_identity() -> None:
    assert move_item([A, B], 1, 1) == [A, B]


def test_delete_closes_the_gap() -> None:
    result = delete_item([A, B, C], 1)
    assert result == [A, C]
    assert offsets(result) == [0.0, 2.0]
    assert total_duration(result) == pytest.approx(3.5)


@pytest.mark.parametrize("index", [-1, 3])
def test_invalid_index_fails(index: int) -> None:
    with pytest.raises(TimelineError):
        delete_item([A, B, C], index)
    with pytest.raises(TimelineError):
        move_item([A, B, C], index, 0)
    with pytest.raises(TimelineError):
        move_item([A, B, C], 0, index)
