# SPDX-License-Identifier: GPL-3.0-or-later
"""Timeline (US3) : placement automatique des scènes et calculs de positions.

La timeline est la liste ordonnée des `TimelineItem` du projet ; les plans se suivent
sans trou ni chevauchement, la position d'un plan est donc la somme des durées précédentes.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from videia.core.project import Clip, TimelineItem
from videia.core.scenes import Scene

MIN_ITEM_DURATION = 0.04  # un plan plus court qu'une image est ignoré


def item_duration(item: TimelineItem) -> float:
    return item.end - item.start


def offsets(timeline: Sequence[TimelineItem]) -> list[float]:
    """Position de début (s) de chaque plan sur la timeline."""
    result: list[float] = []
    position = 0.0
    for item in timeline:
        result.append(position)
        position += item_duration(item)
    return result


def total_duration(timeline: Sequence[TimelineItem]) -> float:
    return sum(item_duration(t) for t in timeline)


def auto_timeline(
    clips: Sequence[Clip], scenes: Mapping[int, Sequence[Scene]]
) -> list[TimelineItem]:
    """Un plan par scène, clips dans l'ordre puis scènes dans l'ordre.

    Un clip sans scène détectée devient un plan unique. Les bornes sont ramenées dans
    la durée du clip (le proxy peut différer de l'original d'une image).
    """
    items: list[TimelineItem] = []
    for index, clip in enumerate(clips):
        clip_scenes = scenes.get(index) or [Scene(0, 0.0, clip.duration)]
        for scene in clip_scenes:
            start = max(0.0, scene.start)
            end = min(scene.end, clip.duration)
            if end - start >= MIN_ITEM_DURATION:
                items.append(TimelineItem(index, start, end))
    return items
